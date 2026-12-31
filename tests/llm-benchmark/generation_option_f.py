"""Benchmark aislado de Generate Assertions. El directorio identifica la campaña."""
import argparse
import asyncio
import fcntl
import json
import os
import platform
import random
import sqlite3
import subprocess
import time
import uuid
import urllib.request
import urllib.error
import math
from pathlib import Path

import generate_assertions_isolated as b

BASE = Path(__file__).resolve().parent
MAX_CALLS = 40


def initialize_ledger(db):
    db.execute("CREATE TABLE IF NOT EXISTS limits (maximum INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS calls (id INTEGER PRIMARY KEY, slot TEXT, kind TEXT, utc TEXT, result TEXT, UNIQUE(slot,kind))")


def reserve(db, maximum, slot, kind, protected=0):
    if not 1 <= maximum <= MAX_CALLS:
        raise ValueError("Presupuesto fuera de rango")
    with db:
        db.execute("BEGIN IMMEDIATE")
        initialize_ledger(db)
        if not db.execute("SELECT COUNT(*) FROM limits").fetchone()[0]:
            db.execute("INSERT INTO limits VALUES (?)", (maximum,))
        limit = min(maximum, db.execute("SELECT maximum FROM limits").fetchone()[0])
        if db.execute("SELECT COUNT(*) FROM calls").fetchone()[0] + protected >= limit:
            raise b.BenchmarkError("PRESUPUESTO")
        return db.execute("INSERT INTO calls(slot,kind,utc) VALUES (?,?,?)", (slot, kind, b.now())).lastrowid


def schedule(models, cases, repetitions, seed):
    rng = random.Random(seed)
    ids = list(models)
    rng.shuffle(ids)
    jobs = []
    for rep in range(repetitions):
        articles = list(cases)
        rng.shuffle(articles)
        for index, case in enumerate(articles):
            offset = (index + rep) % len(ids)
            jobs.extend((m, case, rep+1) for m in ids[offset:]+ids[:offset])
    return jobs


def metadata(model):
    url = b.CATALOG_URL + "/" + model["model"] + "/endpoints"
    with urllib.request.urlopen(url, timeout=25) as response:
        endpoints = json.load(response)["data"]["endpoints"]
    required = {"structured_outputs", "response_format"}
    if model["reasoning_effort"]:
        required.update({"reasoning", "reasoning_effort"})
    return [e for e in endpoints if e["status"] == 0 and
            (not model["provider"] or model["provider"] == e["tag"]) and required.issubset(e["supported_parameters"])]


def load_target():
    import yaml
    os.environ["MAX_ASSERTIONS"] = "7"
    target = b.load_target()
    config = yaml.safe_load((b.ROOT / "k8s/apis/generate-asertions/configmap.yaml").read_text())["data"]
    target.PROMPT = config["PROMPT"]
    schema = target.get_assertions_schema()
    if schema["properties"]["assertions"]["maxItems"] != 7:
        raise ValueError("El esquema no limita a siete aserciones")
    return target, config


def configured_paths(value):
    paths = [value] if isinstance(value, str) else value
    if not isinstance(paths, list) or not paths or not all(isinstance(path, str) and path.strip() for path in paths):
        raise ValueError("Se requiere un fichero o una lista de ficheros")
    return paths


def read_corpus(config_dir, sources):
    cases = {}
    for source in configured_paths(sources):
        additions = b.read_json(config_dir / source)
        if cases.keys() & additions.keys():
            raise ValueError(f"ID GOLD duplicado en {source}")
        cases.update(additions)
    return cases


def build_prompt(target, model, text):
    extension = model.get("prompt_extension", "")
    if not extension and not model.get("prompt_replacements"):
        return target.build_assertions_prompt(text)
    instructions = target.compose_prompt(target.PROMPT, extension)
    prompt = target.build_assertions_prompt(text, instructions=instructions)
    for replacement in model.get("prompt_replacements", []):
        old, new = replacement["old"], replacement["new"]
        if prompt.count(old) != 1:
            raise ValueError(f"Regla de prompt no única: {model['id']}")
        prompt = prompt.replace(old, new, 1)
    return prompt


def configure_models(target, config, config_dir, selected=None):
    models = {model["id"]: dict(model) for model in config["models"]}
    if len(models) != len(config["models"]) or not models or any(not mid or "--" in mid for mid in models):
        raise ValueError("Identificadores de configuración inválidos o duplicados")
    reference = config.get("reference", "B0")
    if "reference" in config and reference not in models:
        raise ValueError("La referencia no pertenece a la matriz")
    models = {mid: models[mid] for mid in selected or models}
    for model in models.values():
        sources = configured_paths(model["prompt_file"]) if "prompt_file" in model else []
        instructions = [(config_dir / source).read_text(encoding="utf-8").strip() for source in sources]
        if any(not instruction for instruction in instructions):
            raise ValueError(f"Instrucciones vacías: {model['id']}")
        # Snapshot the experiment so a resume cannot silently use edited files.
        model["prompt_sources"] = sources
        model["prompt_extension"] = "\n\n".join(instructions)
        replacements = []
        for item in model.get("prompt_replace", []):
            replacements.append({key: (config_dir / item[key]).read_text(encoding="utf-8").strip() for key in ("old", "new")})
        model["prompt_replacements"] = replacements
        model["prompt_hash"] = b.sha256(build_prompt(target, model, "__TEXT__"))
    return models, reference


def verify_prompt_snapshots(target, cfg):
    for mid, model in cfg["models"].items():
        expected = model.get("prompt_hash", cfg["prompt"])
        if expected != b.sha256(build_prompt(target, model, "__TEXT__")):
            raise ValueError(f"Prompt incompatible con la campaña: {mid}")


def validate_acceptance(acceptance):
    limits = {"min_latency_improvement_pct": (-math.inf,100), "max_mean_seconds": (0,math.inf),
              "min_category_accuracy": (0,1), "min_topic_code_accuracy": (0,1)}
    if not isinstance(acceptance, dict) or acceptance.keys() - limits.keys():
        raise ValueError("Criterios de aceptación desconocidos")
    for key, value in acceptance.items():
        if key == "min_latency_improvement_pct" and value is None:
            continue
        lower, upper = limits[key]
        if isinstance(value, bool) or not isinstance(value, (int,float)) or not math.isfinite(value) or not lower <= value <= upper:
            raise ValueError(f"Criterio de aceptación inválido: {key}")
        if key == "max_mean_seconds" and value == 0:
            raise ValueError("La media máxima debe ser positiva")


def validate_gold(cases):
    from common.routing_taxonomy import TopicCode, EvidenceKind, validate_topic_category
    from common.models.protocol_models import JurisdictionContext
    if not cases:
        raise ValueError("Corpus vacío")
    for cid, case in cases.items():
        assertions = case["assertions"]
        if case["id"] != cid or not case["news"].strip() or not 1 <= len(assertions) <= 7:
            raise ValueError(f"GOLD inválido: {cid}")
        ids = set()
        for gold in assertions:
            if not gold["id"] or gold["id"] in ids or not gold["text"].strip() or not gold["required_terms"] or not all(isinstance(term, str) and term.strip() for term in gold["required_terms"]):
                raise ValueError(f"Aserción GOLD inválida: {cid}")
            ids.add(gold["id"])
            topic = TopicCode(gold["expected_topic_code"])
            EvidenceKind(gold["expected_evidence_kind"])
            if not gold.get("category_ids"):
                raise ValueError(f"Categoría GOLD ausente: {cid}/{gold['id']}")
            for category in gold["category_ids"]:
                validate_topic_category(topic, category)
            jurisdiction = (gold.get("expected_context") or {}).get("jurisdiction") or {"scope": "COUNTRY", "country_code": gold.get("expected_country_code")}
            JurisdictionContext.model_validate(jurisdiction)


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    b.write_json(temporary, value)
    os.replace(temporary, path)


def estimate_cost(data, endpoints):
    # Use only an unambiguous effective route and documented token rates.
    candidates = [e for e in endpoints if data.get("provider") and
                  data["provider"].lower() in (str(e.get("provider_name", "")).lower(), str(e.get("tag", "")).lower())]
    if len(candidates) != 1:
        return
    rates = candidates[0].get("pricing", {})
    inp, output = data.get("prompt_tokens"), data.get("completion_tokens")
    prompt_price, output_price = b.price(rates.get("prompt")), b.price(rates.get("completion"))
    if None in (inp, output, prompt_price, output_price):
        return
    cached = data.get("cached_tokens")
    cache_price = b.price(rates.get("input_cache_read"))
    if cached is None and cache_price is not None:
        return
    cached = cached or 0
    if cached and cache_price is None:
        return
    # Reasoning is included in completion_tokens; do not charge it twice.
    reasoning = data.get("reasoning_tokens")
    reasoning_price = b.price(rates.get("internal_reasoning"))
    if reasoning_price is not None and reasoning is None:
        return
    reasoning = reasoning or 0
    if not 0 <= cached <= inp or not 0 <= reasoning <= output:
        return
    data["estimated_input_usd"] = (inp-cached)*prompt_price + cached*(cache_price or 0)
    data["estimated_output_usd"] = (output-reasoning)*output_price + reasoning*(reasoning_price if reasoning_price is not None else output_price)
    data["estimated_cost_usd"] = data["estimated_input_usd"] + data["estimated_output_usd"]


def export_response(out, number, data):
    if "response_body" in data:
        atomic_json(out / "responses" / f"call-{number}.json", data["response_body"])
    if "content" in data:
        path = out / "responses" / f"call-{number}.txt"
        temporary = path.with_suffix(".txt.tmp")
        temporary.write_text(data["content"], encoding="utf-8")
        os.replace(temporary, path)


async def send_attempt(db, out, cfg, maximum, slot, kind, payload, prep, protected, post):
    prior = db.execute("SELECT id,result FROM calls WHERE slot=? AND kind=?", (slot, kind)).fetchone()
    if prior:
        number, raw = prior
        data = json.loads(raw) if raw else {"status": "AMBIGUOUS", "error": "RESERVADA_SIN_RESULTADO", "seconds": None}
        if data.get("request_hash") and data["request_hash"] != b.sha256(payload):
            raise b.BenchmarkError("PETICIÓN_INCOMPATIBLE_CON_REGISTRO")
        # Earlier ledgers may have persisted the content in a separate file.
        response_path = out / "responses" / f"call-{number}.txt"
        if "content" not in data and response_path.exists():
            data.update(content=response_path.read_text(), status="COMPLETED")
        export_response(out, number, data)
        data["replayed"] = True
        return data
    if cfg["max_cost"] is not None:
        costs = [json.loads(r[0]).get("cost_usd") if r[0] else None for r in db.execute("SELECT result FROM calls")]
        if None in costs or sum(costs) >= cfg["max_cost"]:
            raise b.BenchmarkError("LÍMITE_COSTE")
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise b.BenchmarkError("OPENROUTER_API_KEY AUSENTE")
    number = reserve(db, maximum, slot, kind, protected)
    start = time.monotonic()
    mid = slot.split("--")[0]
    model = cfg["models"][mid]
    data = dict(status="AMBIGUOUS", preparation_seconds=prep, ttft=None, requested_model=model["model"],
                requested_provider=model["provider"], requested_effort=model["reasoning_effort"],
                model=None, provider=None, effective_effort=None, retryable=False, request_hash=b.sha256(payload),
                prompt_hash=model.get("prompt_hash", cfg.get("prompt")))
    try:
        body = await post(b.CHAT_URL, key, payload, cfg.get("timeout", 120))
        data["response_body"] = body
        data.update(b.parse_usage(body), model=body.get("model"), provider=body.get("provider"), generation_id=body.get("id"))
        data["cost_usd"] = b.price(data.get("cost_usd"))
        data["content"] = b.response_content(body)
        data["status"] = "COMPLETED"
        data["http_status"] = 200
    except Exception as exc:
        data["status"] = "FAILED"
        cause = exc.reason if isinstance(exc, urllib.error.URLError) else exc
        data["error"] = "TimeoutError" if isinstance(cause, TimeoutError) else type(exc).__name__
        data["http_status"] = getattr(exc, "code", None)
        if isinstance(exc, urllib.error.HTTPError):
            try:
                error = json.loads(exc.read(65536)).get("error", {})
                message = error.get("message")
                if isinstance(message, str):
                    data["error_detail"] = message.replace(key, "[REDACTED]")[:500]
            except (OSError, ValueError, AttributeError):
                pass
        data["retryable"] = (data["http_status"] in {408,429,500,502,503,504} if data["http_status"] else
                             isinstance(exc, (OSError, ValueError, b.BenchmarkError)))
    finally:
        data["seconds"] = time.monotonic()-start
        # Commit response and accounting together before any parsing, export or evaluation.
        with db:
            db.execute("UPDATE calls SET result=? WHERE id=?", (json.dumps(data, ensure_ascii=False), number))
    export_response(out, number, data)
    if data.get("cost_usd") is None:
        estimate_cost(data, cfg["endpoints"][mid])
        with db:
            db.execute("UPDATE calls SET result=? WHERE id=?", (json.dumps(data, ensure_ascii=False), number))
    return data


async def generate(target, model, case, slot, send, attempts=3, retry_delay=1):
    from common.models.protocol_models import build_assertions_document_v2
    start = time.monotonic()
    prompt = build_prompt(target, model, case["news"])
    row = dict(status="FAILED", prompt_seconds=time.monotonic()-start, assertions=[], utc=b.now(), phases=[], reconstructed=False)
    replayed_seconds = 0.0
    unknown_duration = False
    for kind in ("principal", "reparación"):
        stamp = time.monotonic()
        payload = b.request_payload(prompt, target.get_assertions_schema(), model)
        if model["provider"]:
            payload["provider"].update(only=[model["provider"]], allow_fallbacks=False)
        preparation = time.monotonic()-stamp
        phase = dict(kind=kind, preparation_seconds=preparation, attempts=[])
        row["phases"].append(phase)
        for attempt in range(1, attempts+1):
            attempt_kind = kind if attempt == 1 else f"{kind}-reintento-{attempt}"
            try:
                data = await send(slot, attempt_kind, payload, preparation)
            except b.BenchmarkError as exc:
                row["error"] = str(exc)
                break
            phase["attempts"].append({k: v for k,v in data.items() if k not in {"content", "response_body"}})
            if data.get("replayed"):
                row["reconstructed"] = True
                unknown_duration |= data.get("seconds") is None
                replayed_seconds += data.get("seconds") or 0
            if data["status"] == "COMPLETED":
                row.pop("error", None)
                break
            row["error"] = data.get("error", data["status"])
            if not data.get("retryable") or attempt == attempts:
                break
            await asyncio.sleep(retry_delay * attempt)
        if row.get("error"):
            break
        content = data["content"]
        try:
            stamp = time.monotonic()
            try:
                raw = json.loads(content)
            finally:
                phase["parse_seconds"] = time.monotonic()-stamp
            stamp = time.monotonic()
            try:
                diagnostics = {}
                row["generation_diagnostics"] = diagnostics
                assertions = target.parse_assertions_content(raw, diagnostics)
            finally:
                phase["validation_seconds"] = time.monotonic()-stamp
            stamp = time.monotonic()
            try:
                doc = build_assertions_document_v2(text=case["news"], assertions=assertions, mode="LIGHT", provider="openrouter", model=data.get("model") or model["model"])
            finally:
                phase["v2_seconds"] = time.monotonic()-stamp
            row.update(status="COMPLETED", assertions=[a.model_dump(mode="json") for a in assertions], document=doc.model_dump(mode="json"))
            break
        except (ValueError, TypeError, target.LLMResponseError) as exc:
            phase["schema_error"] = type(exc).__name__
            row["error"] = "SCHEMA_INVALID"
            if kind == "principal":
                stamp = time.monotonic()
                prompt = target.build_assertions_repair_prompt(content,str(exc))
                phase["repair_prompt_seconds"] = time.monotonic()-stamp
    elapsed = time.monotonic()-start
    row["duration_seconds"] = None if row["reconstructed"] else elapsed
    row["reconstructed_seconds"] = elapsed+replayed_seconds if row["reconstructed"] and not unknown_duration else None
    return row


def evaluate_row(path, row, case):
    # Persist structural success before the independent local evaluator runs.
    atomic_json(path, row)
    if row["status"] == "COMPLETED":
        try:
            row["quality"] = b.quality(case, row["assertions"], extraction_only=True)
            row.pop("evaluation_error", None)
        except Exception as exc:
            row["evaluation_error"] = type(exc).__name__
        atomic_json(path, row)


async def run_campaign(target, out, cfg, db, maximum, post=None):
    post = post or b.post_json
    (out/"responses").mkdir(exist_ok=True)
    with db:
        initialize_ledger(db)
        if not db.execute("SELECT 1 FROM limits").fetchone():
            db.execute("INSERT INTO limits VALUES (?)", (cfg["maximum"],))
    for idx, (mid,cid,rep) in enumerate(cfg["plan"]):
        slot = f"{mid}--{cid}--{rep}"
        print(slot, flush=True)
        if cfg["dry_run"] or not cfg["endpoints"][mid]:
            continue
        path = out/"responses"/(slot+".json")
        case = cfg["cases"][cid]
        if path.exists():
            row = b.read_json(path)
            if row["status"] == "COMPLETED" and (row.get("quality") is None or row.get("evaluation_error")):
                evaluate_row(path, row, case)
            if row.get("error") not in {"PRESUPUESTO", "LÍMITE_COSTE"}:
                continue
        protected = sum(r == 1 and bool(cfg["endpoints"][m]) and not db.execute("SELECT 1 FROM calls WHERE slot=?", (f"{m}--{c}--{r}",)).fetchone()
                        for m,c,r in cfg["plan"][idx+1:])
        async def send(slot, kind, payload, prep):
            return await send_attempt(db, out, cfg, maximum, slot, kind, payload, prep,
                                      protected if kind != "principal" else 0, post)
        row = await generate(target, cfg["models"][mid], case, slot, send, cfg.get("attempts",3), cfg.get("retry_delay",1))
        evaluate_row(path, row, case)
    cfg["end"] = b.now()
    atomic_json(out/"configuration.json", cfg)
    report(out, cfg, db)

def report(out, cfg, db):
    from generation_option_f_report import render
    calls=[]
    for number,slot,kind,utc,result in db.execute("SELECT * FROM calls ORDER BY id"):
        data = json.loads(result) if result else {"status":"RESERVADA_SIN_RESULTADO"}
        data.pop("content", None)
        data.pop("response_body", None)
        calls.append(dict(number=number,slot=slot,kind=kind,utc=utc,**data))
    rows=[dict(slot=p.stem,**b.read_json(p)) for p in sorted((out/"responses").glob("*.json")) if "--" in p.stem]
    render(out,cfg,calls,rows)


async def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config",type=Path,default=BASE/"config/option_f.json")
    p.add_argument("--max-calls",type=int,default=40,choices=range(1,41))
    p.add_argument("--models",nargs="+")
    p.add_argument("--cases",nargs="+")
    p.add_argument("--repetitions",type=int,default=2)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--max-cost-usd",type=float,help="Umbral de coste acumulado antes de enviar la siguiente llamada; no limita su coste remoto")
    p.add_argument("--dry-run",action="store_true")
    p.add_argument("--report-only",action="store_true")
    p.add_argument("--resume",action="store_true")
    p.add_argument("--output-dir",type=Path)
    a=p.parse_args()
    if sum((a.dry_run, a.report_only, a.resume)) > 1:
        p.error("Los modos dry-run, resume y report-only son mutuamente excluyentes")
    if (a.resume or a.report_only) and (not a.output_dir or not (a.output_dir/"budget.sqlite").is_file() or not (a.output_dir/"configuration.json").is_file()):
        p.error("Se requiere el directorio de una campaña existente con su presupuesto y configuración")
    out=a.output_dir or BASE/"results/generation-option-f"/str(uuid.uuid4())
    out.mkdir(parents=True,exist_ok=a.resume or a.report_only)
    lock=(out/"campaign.lock").open("a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    db=sqlite3.connect(out/"budget.sqlite")
    if a.report_only:
        report(out,b.read_json(out/"configuration.json"),db)
        return
    target, production = load_target()
    schema = target.get_assertions_schema()
    if a.resume:
        cfg = b.read_json(out/"configuration.json")
        # A missing or unreadable ledger cannot establish the remaining budget.
        db.execute("SELECT id, result FROM calls LIMIT 1").fetchall()
        if cfg["dry_run"] or cfg["schema"] != b.sha256(schema) or cfg["prompt"] != b.sha256(target.build_assertions_prompt("__TEXT__")):
            raise ValueError("Campaña incompatible")
        verify_prompt_snapshots(target, cfg)
        validate_acceptance(cfg.get("acceptance",{}))
        validate_gold(cfg["cases"])
    else:
        config = b.read_json(a.config)
        validate_acceptance(config.get("acceptance",{}))
        cases = read_corpus(a.config.parent, config["corpus"])
        validate_gold(cases)
        models, reference = configure_models(target, config, a.config.parent, a.models)
        cases = {k:cases[k] for k in a.cases or cases}
        if a.repetitions < 1:
            raise ValueError("Repeticiones inválidas")
        if a.max_cost_usd is not None and (not math.isfinite(a.max_cost_usd) or a.max_cost_usd <= 0):
            raise ValueError("Límite económico inválido")
        cfg = dict(models=models, reference=reference, acceptance=config.get("acceptance",{}), cases=cases, plan=schedule(models,cases,a.repetitions,a.seed), seed=a.seed,
                   maximum=a.max_calls,max_cost=a.max_cost_usd,dry_run=a.dry_run,start=b.now(),python=platform.python_version(),
                   schema=b.sha256(schema),prompt=b.sha256(target.build_assertions_prompt("__TEXT__")),
                   commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=b.ROOT,text=True).strip(),endpoints={},
                   timeout=float(production["HTTP_TIMEOUT"]), attempts=int(production["LLM_MAX_RETRIES"]), retry_delay=float(production["LLM_RETRY_DELAY"]))
        for k,m in models.items():
            try:
                cfg["endpoints"][k] = metadata(m)
            except urllib.error.HTTPError as exc:
                if exc.code != 404:
                    raise
                cfg["endpoints"][k] = []
        atomic_json(out/"configuration.json",cfg)
    if not cfg["dry_run"] and not os.environ.get("OPENROUTER_API_KEY"):
        raise b.BenchmarkError("OPENROUTER_API_KEY AUSENTE")
    await run_campaign(target, out, cfg, db, min(a.max_calls,cfg["maximum"]))
    print(out)

if __name__=="__main__":
    asyncio.run(main())
