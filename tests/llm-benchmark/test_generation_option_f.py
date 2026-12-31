import sqlite3
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import Mock
import pytest
import generation_option_f as f


def send(args):
    path,i=args
    db=sqlite3.connect(path)
    try:
        try:
            f.reserve(db,40,str(i),'reparación' if i%2 else 'principal')
        except f.b.BenchmarkError:
            return False
        with pytest.raises(TimeoutError):
            Mock(side_effect=TimeoutError)()
        return True
    finally:
        db.close()


def test_concurrent_budget(tmp_path):
    with ProcessPoolExecutor(4) as pool:
        assert sum(pool.map(send,[(str(tmp_path/'ledger'),i) for i in range(90)]))==40


def test_repair_reserve_and_resume(tmp_path):
    db=sqlite3.connect(tmp_path/'ledger')
    f.reserve(db,2,'a','principal')
    with pytest.raises(f.b.BenchmarkError):
        f.reserve(db,40,'a','reparación',1)
    f.reserve(db,40,'b','principal')
    with pytest.raises(f.b.BenchmarkError):
        f.reserve(db,40,'b','reparación')
    with pytest.raises(ValueError):
        f.reserve(db,41,'x','principal')


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    import socket
    def forbidden(*args, **kwargs):
        pytest.fail("Unexpected network connection")
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(f.urllib.request, "urlopen", forbidden)
    # Execute the simulated urllib transport synchronously. The sandbox blocks
    # the event loop's cross-thread socket wakeups.
    async def inline_thread(func, *args, **kwargs):
        return func(*args, **kwargs)
    monkeypatch.setattr(f.b.asyncio, "to_thread", inline_thread)
    monkeypatch.setenv("OPENROUTER_API_KEY", "simulation-only")
    target, _ = f.load_target()
    cases = f.b.read_json(f.BASE / "config/option_f_cases.json")
    f.validate_gold(cases)
    config = f.b.read_json(f.BASE / "config/option_f.json")
    models = {m["id"]:m for m in config["models"]}
    cfg = dict(models=models, cases=cases, plan=[("B0", "C1", 1)], maximum=40, max_cost=None,
               endpoints={m: [{"tag": "test", "provider_name": "Test", "pricing": {"prompt": "0.01", "completion": "0.02"}}] for m in models},
               dry_run=False, start=f.b.now(), attempts=3, retry_delay=0)
    db = sqlite3.connect(tmp_path / "ledger.sqlite")
    f.initialize_ledger(db)
    yield target, cfg, db, tmp_path
    db.close()


def assertions_for(case):
    return [dict(text=g["text"], categoryId=g["category_ids"][0], topic_code=g["expected_topic_code"],
                 evidence_kind=g["expected_evidence_kind"], context={"jurisdiction": {"scope": "COUNTRY", "country_code":
                     g.get("expected_country_code") or g["expected_context"]["jurisdiction"]["country_code"]}},
                 search_hints={"search_keywords": [g["text"]], "suggested_queries": [g["text"]]}) for g in case["assertions"]]


def simulated_http(monkeypatch, replies):
    import io
    import json
    observed = []
    class Response(io.BytesIO):
        pass
    def request(req, timeout):
        assert req.full_url == f.b.CHAT_URL
        assert req.method == "POST"
        payload = json.loads(req.data)
        assert payload["response_format"]["json_schema"]["strict"] is True
        assert payload["response_format"]["json_schema"]["schema"]["properties"]["assertions"]["maxItems"] == 7
        observed.append(payload)
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return Response(json.dumps({"id": "simulated", "model": payload["model"], "provider": "Test",
                                    "choices": [{"message": {"content": json.dumps(reply)}}],
                                    "usage": {"prompt_tokens": 30, "completion_tokens": 20, "total_tokens": 50,
                                              "cost": 0.01, "completion_tokens_details": {"reasoning_tokens": 5}}}).encode())
    monkeypatch.setattr(f.urllib.request, "urlopen", request)
    return observed


def test_gold_without_verdicts_and_local_quality(isolated):
    _, cfg, _, _ = isolated
    for case in cfg["cases"].values():
        assert all("expected_verdict" not in g for g in case["assertions"])
        score = f.b.quality(case, assertions_for(case), extraction_only=True)
        assert score["extraction"]["f1"] == 1
        assert score["classification"]["category_accuracy"] == 1
        assert score["preservation"]["jurisdiction"]["accuracy"] == 1
        assert score["preservation"]["dates"]["accuracy"] == 1
        assert score["search_hints"]["suggested_queries"] == 1
        assert all("expected_verdict" not in m for m in score["matches"])
    case = cfg["cases"]["C4"]
    assertions = assertions_for(case)
    assertions[-1]["text"] = assertions[-1]["text"].replace("no va", "va").replace("14 %", "15 %").replace("12 de març", "13 de març")
    assertions[-1]["context"]["jurisdiction"]["country_code"] = "US"
    score = f.b.quality(case, assertions, extraction_only=True)
    assert score["extraction"]["recall"] < 1
    for key in ("dates", "quantities", "negations", "jurisdiction"):
        assert score["preservation"][key]["accuracy"] < 1
    case["assertions"][0].pop("category_ids")
    with pytest.raises(ValueError):
        f.validate_gold(cfg["cases"])


def test_full_http_retry_repair_and_report(isolated, monkeypatch):
    import asyncio
    target, cfg, db, out = isolated
    case = cfg["cases"]["C1"]
    observed = simulated_http(monkeypatch, iter([TimeoutError(), {"invalid": True}, {"assertions": assertions_for(case)}]))
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 3
    assert observed[0] == observed[1]
    assert observed[1]["messages"] != observed[2]["messages"]
    row = f.b.read_json(out/"responses/B0--C1--1.json")
    assert row["status"] == "COMPLETED"
    assert row["document"]["schema_version"] == "assertions-document-v2"
    assert row["quality"]["extraction"]["f1"] == 1
    assert len(row["phases"]) == 2
    assert f.b.read_json(out/"budget.json")["used"] == 3
    assert "TimeoutError" in (out/"calls.jsonl").read_text()
    assert "Test" in (out/"summary.md").read_text()
    report = (out/"report.html").read_text()
    assert '<table><thead>' in report
    assert '<nav aria-label="Secciones del informe">' in report
    assert '<figure><img src="charts/' in report
    assert '<details><summary>JSON completo</summary>' in report
    assert '<pre style="white-space:pre-wrap">' not in report
    assert f.b.read_json(out/"costs.json")["actual_usd"] is None
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 3


def test_evaluation_failure_is_persisted_and_resume_is_local(isolated, monkeypatch):
    import asyncio
    target, cfg, db, out = isolated
    observed = simulated_http(monkeypatch, iter([{"assertions": assertions_for(cfg["cases"]["C1"])}]))
    path = out/"responses/B0--C1--1.json"
    def fail(*args, **kwargs):
        assert f.b.read_json(path)["status"] == "COMPLETED"
        raise RuntimeError("simulated evaluator failure")
    with monkeypatch.context() as patch:
        patch.setattr(f.b, "quality", fail)
        asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert f.b.read_json(path)["evaluation_error"] == "RuntimeError"
    assert "RuntimeError" in (out/"results.json").read_text()
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 1
    assert f.b.read_json(path)["quality"]["extraction"]["f1"] == 1
    assert "evaluation_error" not in f.b.read_json(path)


def test_recover_saved_http_response_and_ambiguous_reservation(isolated, monkeypatch):
    import asyncio
    target, cfg, db, out = isolated
    slot = "B0--C1--1"
    case = cfg["cases"]["C1"]
    observed = simulated_http(monkeypatch, iter([{"assertions": assertions_for(case)}]))
    (out/"responses").mkdir()
    payload = f.b.request_payload(target.build_assertions_prompt(case["news"]), target.get_assertions_schema(), cfg["models"]["B0"])
    asyncio.run(f.send_attempt(db, out, cfg, 40, slot, "principal", payload, 0, 0, f.b.post_json))
    (out/"responses/call-1.txt").unlink()  # SQLite retains the response even before export.
    cfg["plan"].append(("B0", "C1", 2))
    f.reserve(db, 40, "B0--C1--2", "principal")
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 1
    assert f.b.read_json(out/"responses/B0--C1--1.json")["status"] == "COMPLETED"
    assert f.b.read_json(out/"responses/B0--C1--2.json")["error"] == "RESERVADA_SIN_RESULTADO"
    assert f.b.read_json(out/"budget.json")["used"] == 2


def test_full_campaign_cap_counts_failed_retries_and_repairs(isolated, monkeypatch):
    import asyncio
    import itertools
    target, cfg, db, out = isolated
    cfg["plan"] = f.schedule(cfg["models"], cfg["cases"], 2, 42)
    observed = simulated_http(monkeypatch, itertools.cycle([TimeoutError(), {"invalid": True}]))
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 40
    assert db.execute("SELECT count(*) FROM calls").fetchone()[0] == 40
    assert db.execute("SELECT count(*) FROM calls WHERE kind='principal' AND slot LIKE '%--1'").fetchone()[0] == 20
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 40


def test_production_payload_equivalence_and_smoke_cap(isolated, monkeypatch):
    import asyncio
    import itertools
    from common.llm.openrouter import OpenAICompatibleProvider
    target, cfg, db, out = isolated
    case = cfg["cases"]["C1"]
    reference = cfg["models"]["B0"]
    production = OpenAICompatibleProvider("openrouter")._payload(target.build_assertions_llm_request(case["news"], reference["model"]))
    assert f.b.request_payload(target.build_assertions_prompt(case["news"]), target.get_assertions_schema(), reference) == production
    cfg["plan"] = f.schedule(cfg["models"], {"C1":case}, 1, 42)
    cfg["maximum"] = 5
    observed = simulated_http(monkeypatch, itertools.repeat({"invalid": True}))
    asyncio.run(f.run_campaign(target, out, cfg, db, 5))
    assert len(observed) == 5
    assert f.b.read_json(out/"budget.json") == {"used":5,"maximum":5,"remaining":0}
    for payload in observed:
        model = next(m for m in cfg["models"].values() if m["model"] == payload["model"])
        if model["provider"]:
            assert payload["provider"]["only"] == [model["provider"]]
            assert payload["provider"]["allow_fallbacks"] is False
            assert payload["reasoning"]["effort"] == model["reasoning_effort"]
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 5


def test_resume_preserves_original_budget_after_lower_limit(isolated, monkeypatch):
    import asyncio
    import itertools
    target, cfg, db, out = isolated
    case = cfg["cases"]["C1"]
    cfg["plan"] = f.schedule(cfg["models"], {"C1":case}, 1, 42)
    observed = simulated_http(monkeypatch, itertools.repeat({"assertions": assertions_for(case)}))
    asyncio.run(f.run_campaign(target, out, cfg, db, 2))
    assert len(observed) == 2
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 5
    assert f.b.read_json(out/"budget.json")["used"] == 5


def test_dry_run_and_offline_report_without_credentials(isolated, monkeypatch):
    import asyncio
    import sys
    target, cfg, db, out = isolated
    monkeypatch.delenv("OPENROUTER_API_KEY")
    cfg["dry_run"] = True
    cfg["plan"] = f.schedule(cfg["models"], cfg["cases"], 2, 42)
    # Exercise offline report regeneration against the same SQLite file the CLI expects.
    cli_db = sqlite3.connect(out/"budget.sqlite")
    try:
        asyncio.run(f.run_campaign(target, out, cfg, cli_db, 40))
    finally:
        cli_db.close()
    assert f.b.read_json(out/"budget.json")["used"] == 0
    assert (out/"calls.jsonl").read_text() == ""
    monkeypatch.setattr(sys, "argv", ["generation_option_f.py", "--report-only", "--output-dir", str(out)])
    asyncio.run(f.main())
    assert f.b.read_json(out/"budget.json")["remaining"] == 40


def test_cost_estimation_does_not_double_count_reasoning_tokens():
    usage = dict(provider="Test", prompt_tokens=30, completion_tokens=20, reasoning_tokens=5, cached_tokens=10)
    endpoints = [{"provider_name":"Test", "pricing":{"prompt":"0.01","completion":"0.02","input_cache_read":"0.001","internal_reasoning":"0.03"}}]
    f.estimate_cost(usage, endpoints)
    assert usage["estimated_input_usd"] == pytest.approx(0.21)
    assert usage["estimated_output_usd"] == pytest.approx(0.45)
    assert usage["estimated_cost_usd"] == pytest.approx(0.66)


def test_gold_accepts_exact_source_count_in_any_grouping(isolated):
    _, cfg, _, _ = isolated
    case = cfg["cases"]["C1"]
    assertions = assertions_for(case)
    for value in ("49.077.984", "49\u202f077\u202f984", "49 077 984"):
        assertions[0]["text"] = f"La población residente de España era de {value} habitantes al comienzo de 2025."
        assert f.b.quality(case, assertions, extraction_only=True)["extraction"]["f1"] == 1
    assertions[0]["text"] = "La población residente de España era de 48.077.984 habitantes al comienzo de 2025."
    assert f.b.quality(case, assertions, extraction_only=True)["extraction"]["f1"] < 1


def test_http_error_detail_is_recorded_without_credential(isolated, monkeypatch):
    import asyncio
    import io
    import urllib.error
    target, cfg, db, out = isolated
    error = urllib.error.HTTPError(f.b.CHAT_URL, 400, "Bad Request", {}, io.BytesIO(b'{"error":{"message":"Unsupported parameter, key simulation-only"}}'))
    observed = simulated_http(monkeypatch, iter([error]))
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 1
    assert "Unsupported parameter" in (out/"calls.jsonl").read_text()
    assert "simulation-only" not in (out/"calls.jsonl").read_text()


def test_classification_matrix_uses_snapshotted_prompts(isolated, monkeypatch):
    import asyncio
    import json
    import itertools
    target, cfg, db, out = isolated
    config_dir = f.BASE / "config"
    config = f.b.read_json(config_dir / "option_f_classification.json")
    cases = f.read_corpus(config_dir, config["corpus"])
    f.validate_gold(cases)
    assert len(cases) == 8
    for case in cases.values():
        assert f.b.quality(case, assertions_for(case), extraction_only=True)["extraction"]["f1"] == 1
    models, reference = f.configure_models(target, config, config_dir)
    assert reference == "F01-A"
    news = cases["C1"]["news"]
    production_prompt = target.build_assertions_prompt(news)
    assert f.build_prompt(target, models["F01-A"], news) == production_prompt
    assert "CRITERIOS DE CLASIFICACIÓN SEMÁNTICA" in f.build_prompt(target, models["F01-B"], news)
    assert "EJEMPLOS DE ELECCIÓN" not in f.build_prompt(target, models["F01-B"], news)
    assert "EJEMPLOS DE ELECCIÓN" in f.build_prompt(target, models["F01-C"], news)
    assert models["F01-C"]["prompt_hash"] == models["F01-D"]["prompt_hash"]
    assert len({models[mid]["prompt_hash"] for mid in ("F01-A","F01-B","F01-C")}) == 3
    assert target.build_assertions_prompt(news) == production_prompt
    cfg.update(models=models, reference=reference, acceptance=config["acceptance"], cases={"C1":cases["C1"]},
               plan=f.schedule(models, {"C1":cases["C1"]}, 1, 42), prompt=f.b.sha256(target.build_assertions_prompt("__TEXT__")),
               endpoints={mid: [{"tag":"cerebras/fp16"}] for mid in models})
    f.verify_prompt_snapshots(target, cfg)
    observed = simulated_http(monkeypatch, itertools.repeat({"assertions": assertions_for(cases["C1"])}))
    asyncio.run(f.run_campaign(target, out, cfg, db, 40))
    assert len(observed) == 4
    for payload, (mid, _, _) in zip(observed, cfg["plan"]):
        assert payload["messages"][0]["content"] == f.build_prompt(target, models[mid], news)
        assert payload["reasoning"]["effort"] == models[mid]["reasoning_effort"]
        assert payload["provider"]["only"] == ["cerebras/fp16"]
        assert payload["provider"]["allow_fallbacks"] is False
    assert f.b.read_json(out/"budget.json")["used"] == 4
    report = (out/"summary.md").read_text()
    assert "Referencia de comparación: F01-A" in report
    assert "Delta_categoría" in report and "Delta_tema" in report
    assert "| F01-A | 1 | 0 | 0 |" in report
    assert len(json.loads((out/"configuration.json").read_text())["models"]) == 4


def test_prompt_snapshot_resumes_without_reading_changed_file(isolated):
    target, cfg, _, out = isolated
    path = out/"prompt.txt"
    path.write_text("Instrucciones originales de clasificación.")
    config = {"reference":"F01", "models":[dict(cfg["models"]["F01"], prompt_file="prompt.txt")]}
    models, _ = f.configure_models(target, config, out)
    cfg.update(models=models, prompt=f.b.sha256(target.build_assertions_prompt("__TEXT__")))
    before = f.build_prompt(target, models["F01"], "Texto de prueba")
    path.write_text("Contenido editado posteriormente.")
    f.verify_prompt_snapshots(target, cfg)
    assert f.build_prompt(target, models["F01"], "Texto de prueba") == before
    models["F01"]["prompt_extension"] = "Alteración del snapshot"
    with pytest.raises(ValueError, match="Prompt incompatible"):
        f.verify_prompt_snapshots(target, cfg)
    config["models"][0]["prompt_file"] = "missing.txt"
    with pytest.raises(FileNotFoundError):
        f.configure_models(target, config, out)


def test_percentage_denominator_does_not_create_spurious_quantity_conflict(isolated):
    _, cfg, _, _ = isolated
    case = cfg["cases"]["C1"]
    assertions = assertions_for(case)
    assertions[1]["text"] = assertions[1]["text"].replace("toda la electricidad", "la electricidad")
    assert f.b.quality(case, assertions, extraction_only=True)["extraction"]["f1"] == 1
    assertions[1]["text"] = assertions[1]["text"].replace("56,8 %", "57,8 %")
    assert f.b.quality(case, assertions, extraction_only=True)["extraction"]["f1"] < 1


def test_local_generator_matches_quality_reference(isolated, monkeypatch):
    import json
    import yaml

    target, _, _, _ = isolated
    directory = f.BASE / "config/generate-assertions-quality"
    matrix = f.b.read_json(directory / "p1_interaction.json")
    models, reference = f.configure_models(target, matrix, directory)
    model = models[reference]
    cases = f.read_corpus(directory, matrix["corpus"])
    f.validate_gold(cases)

    root = f.b.ROOT / "k8s/apis/generate-asertions"
    settings = yaml.safe_load((root / "configmap.yaml").read_text())["data"]
    patch = root / "overlays/local/patch-classification.yaml"
    settings.update(yaml.safe_load(patch.read_text())["data"])
    for key in ("PROMPT", "PROMPT_EXTENSION", "MAX_ASSERTIONS", "TEMPERATURE", "OPENROUTER_MODEL"):
        monkeypatch.setenv(key, settings[key])
    local = f.b.load_target()
    assert local.OPENROUTER_MODEL == model["model"]
    options = json.loads(settings["OPENROUTER_MODEL_OPTIONS"])[local.OPENROUTER_MODEL]
    for key in ("provider", "reasoning_effort"):
        assert options[key] == model[key]
    assert local.TEMPERATURE == model["temperature"]
    assert local.get_assertions_schema() == target.get_assertions_schema()
    for case in cases.values():
        news = case["news"]
        assert local.build_assertions_prompt(news) == f.build_prompt(target, model, news)
