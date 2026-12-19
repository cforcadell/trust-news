"""Informes offline de Opción F."""
import csv
import html
import json
import statistics
from collections import defaultdict
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path
import generate_assertions_isolated as b


def mean(values):
    values=[v for v in values if isinstance(v,(int,float))]
    return statistics.mean(values) if values else None


def sum_known(values):
    return sum(values) if values and all(isinstance(v, (int, float)) for v in values) else None


def cost_value(call):
    return call.get("cost_usd") if call.get("cost_usd") is not None else call.get("estimated_cost_usd")


def fmt(x):
    return "N/D" if x is None else f"{x:.5g}" if isinstance(x,float) else str(x).replace("|","／").replace("\n"," ")


@dataclass
class Table:
    headers: list
    rows: list

    def markdown(self):
        def cell(value):
            return fmt(json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value)
        return "\n".join("| " + " | ".join(map(cell, row)) + " |" for row in [self.headers, ["---"] * len(self.headers), *self.rows])

    def html(self):
        headings = "".join(f'<th scope="col">{html.escape(fmt(value))}</th>' for value in self.headers)
        body = []
        for row in self.rows:
            cells = "".join(f'<td>{html_cell(value)}</td>' for value in row)
            body.append(f"<tr>{cells}</tr>")
        return f'<div class="table-scroll"><table><thead><tr>{headings}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def html_cell(value):
    if isinstance(value, list):
        if not value:
            return '<span class="muted">Sin aserciones</span>'
        assertions = []
        for item in value:
            hints = item.get("search_hints") or {}
            classification = " · ".join(str(item.get(key, "N/D")) for key in ("categoryId", "topic_code", "evidence_kind"))
            queries = "".join(f"<li>{html.escape(str(query))}</li>" for query in hints.get("suggested_queries", []))
            assertions.append(f'<div class="assertion"><p>{html.escape(item.get("text", ""))}</p><small>{html.escape(classification)}</small>'
                              f'<ul>{queries}</ul></div>')
        raw = html.escape(json.dumps(value, ensure_ascii=False, indent=2))
        return "".join(assertions) + f'<details><summary>JSON completo</summary><pre>{raw}</pre></details>'
    return html.escape(fmt(value))


def table(headers, rows):
    return Table(headers, rows)


def markdown_block(block):
    if isinstance(block, Table):
        return block.markdown()
    if isinstance(block, Path):
        return f"![{block.stem}](charts/{block.name})"
    if isinstance(block, list):
        return "\n".join("- " + item for item in block)
    return block


def html_block(block):
    if isinstance(block, Table):
        return block.html()
    if isinstance(block, list):
        return "<ul>" + "".join(f"<li>{html.escape(item)}</li>" for item in block) + "</ul>"
    return "".join(f"<p>{html.escape(paragraph)}</p>" for paragraph in block.split("\n\n") if paragraph)


def render_html(sections, run_name):
    navigation, content = [], []
    for index, (title, blocks) in enumerate(sections):
        anchor = f"section-{index + 1}"
        heading = html.escape(title)
        navigation.append(f'<a href="#{anchor}">{heading}</a>')
        if all(isinstance(block, Path) for block in blocks):
            charts = []
            for path in blocks:
                caption = html.escape(path.stem.replace("-", " ").capitalize())
                charts.append(f'<figure><img src="charts/{html.escape(path.name, quote=True)}" alt="{caption}"><figcaption>{caption}</figcaption></figure>')
            body = '<div class="charts">' + "".join(charts) + '</div>'
        else:
            body = "".join(html_block(block) for block in blocks)
        content.append(f'<section id="{anchor}"><h2>{heading}</h2>{body}</section>')
    return f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Opción F · Generate Assertions</title>
<style>
:root {{ color-scheme: light; font-family: system-ui, -apple-system, sans-serif; color: #17243b; background: #f3f5f8; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-size: 15px; line-height: 1.55; }}
header {{ background: #13253d; color: #fff; padding: 28px clamp(18px, 4vw, 56px); }}
header h1 {{ margin: 0; font-size: clamp(24px, 3vw, 34px); font-weight: 650; }}
header p {{ margin: 5px 0 0; color: #cbd9ea; font-size: 14px; }}
.layout {{ display: grid; grid-template-columns: minmax(180px, 230px) minmax(0, 1fr); gap: 24px; max-width: 1800px; margin: auto; padding: 24px; }}
nav {{ position: sticky; top: 20px; align-self: start; max-height: calc(100vh - 40px); overflow: auto; padding: 12px; background: white; border: 1px solid #dce3eb; border-radius: 8px; }}
nav a {{ display: block; color: #285880; font-size: 13px; padding: 6px 9px; text-decoration: none; border-radius: 4px; }}
nav a:hover, nav a:focus-visible {{ background: #e8f1fa; text-decoration: underline; }}
main {{ min-width: 0; }}
section {{ background: white; border: 1px solid #dce3eb; border-radius: 8px; padding: 22px; margin: 0 0 18px; scroll-margin-top: 16px; }}
h2 {{ font-size: 20px; margin: 0 0 14px; font-weight: 650; }}
p {{ margin: 0 0 10px; }}
.table-scroll {{ overflow-x: auto; margin: 12px 0; border: 1px solid #dce3eb; border-radius: 6px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }}
th, td {{ text-align: left; vertical-align: top; padding: 10px 12px; border-bottom: 1px solid #e3e9f0; }}
th {{ background: #e9eff6; color: #172c45; font-weight: 650; white-space: normal; }}
td {{ white-space: nowrap; }}
tbody tr:nth-child(even) {{ background: #f8fafc; }}
tbody tr:hover {{ background: #edf5fc; }}
tbody tr:last-child td {{ border-bottom: 0; }}
.assertion {{ min-width: min(440px, 65vw); max-width: 860px; white-space: normal; padding: 10px 0; border-bottom: 1px solid #dce3eb; }}
.assertion p {{ font-weight: 500; margin: 0 0 5px; }}
.assertion small, .muted {{ color: #52657b; }}
.assertion ul {{ margin: 4px 0; padding-left: 20px; color: #374c63; }}
details {{ white-space: normal; margin: 8px 0; }}
summary {{ cursor: pointer; color: #285880; font-weight: 500; }}
pre {{ white-space: pre-wrap; overflow-wrap: anywhere; max-width: 800px; background: #f0f3f7; padding: 12px; border-radius: 4px; }}
.charts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 16px; }}
figure {{ padding: 10px; margin: 0; border: 1px solid #dce3eb; border-radius: 6px; }}
figure img {{ display: block; width: 100%; height: auto; }}
figcaption {{ color: #52657b; font-size: 13px; text-align: center; }}
@media (max-width: 850px) {{ .layout {{ grid-template-columns: minmax(0, 1fr); padding: 12px; }} nav {{ position: static; max-height: none; display: flex; flex-wrap: wrap; }} section {{ padding: 14px; }} }}
@media print {{ nav {{ display: none; }} .layout {{ display: block; padding: 0; }} section {{ break-inside: avoid; border: 0; }} }}
</style>
</head>
<body>
<header><h1>Opción F · Generate Assertions</h1><p>{html.escape(run_name)}</p></header>
<div class="layout"><nav aria-label="Secciones del informe">{"".join(navigation)}</nav><main>{"".join(content)}</main></div>
</body>
</html>
"""


def paired_assessment(mid, matches, cases, available, reference="B0", acceptance=None):
    acceptance = acceptance or {}
    pairs = [(r,o) for r,o in matches if r.get("quality") and o.get("quality")]
    recall_delta = mean([r["quality"]["extraction"]["recall"]-o["quality"]["extraction"]["recall"] for r,o in pairs])
    f1_delta = mean([r["quality"]["extraction"]["f1"]-o["quality"]["extraction"]["f1"] for r,o in pairs])
    classification_scores = {}
    classification_deltas = {}
    for metric in ("category_accuracy", "topic_code_accuracy"):
        measured = [(r["quality"]["classification"].get(metric), o["quality"]["classification"].get(metric)) for r,o in pairs]
        measured = [(candidate, baseline) for candidate, baseline in measured if candidate is not None and baseline is not None]
        classification_scores[metric] = mean([candidate for candidate, _ in measured])
        classification_deltas[metric] = mean([candidate-baseline for candidate, baseline in measured])
    cost_pairs = [(r,o) for r,o in pairs if r["cost"] is not None and o["cost"] is not None]
    baseline_cost = mean([o["cost"] for r,o in cost_pairs])
    cost_delta = 100*(mean([r["cost"] for r,o in cost_pairs])/baseline_cost-1) if baseline_cost else None
    seconds = [r["seconds"] for r,o in pairs]
    med = statistics.median(seconds) if seconds else None
    p95 = b.percentile(seconds,.95) if seconds else None
    paired_base = mean([o["seconds"] for r,o in pairs])
    paired_improvement = 100*(1-mean(seconds)/paired_base) if paired_base else None
    min_improvement = acceptance.get("min_latency_improvement_pct", 50)
    max_mean = acceptance.get("max_mean_seconds")
    classification_targets = {metric: acceptance["min_"+metric] for metric in classification_scores if "min_"+metric in acceptance}
    if not available:
        classification = "INCOMPATIBLE"
    elif mid == reference:
        classification = "REFERENCIA"
    elif {r["case"] for r,o in pairs} != set(cases):
        classification = "EVIDENCIA INSUFICIENTE"
    elif round(recall_delta, 6) < -.02 or round(f1_delta, 6) < -.02:
        classification = "DESCARTADO POR CALIDAD"
    elif any(classification_scores[metric] is None or classification_scores[metric] < minimum for metric, minimum in classification_targets.items()):
        classification = "NO ALCANZA OBJETIVO DE CLASIFICACIÓN"
    elif (min_improvement is not None and (paired_improvement is None or paired_improvement < min_improvement)) or (max_mean is not None and mean(seconds) > max_mean) or med > 15 or p95 > 30:
        classification = "DESCARTADO POR LATENCIA"
    else:
        # Structural and heuristic metrics cannot resolve semantic degradation
        # or query usefulness; a human must review the stored responses.
        classification = "PROMETEDOR CON RESERVAS"
    return [mid,len(pairs),recall_delta,f1_delta,classification_scores["category_accuracy"],classification_deltas["category_accuracy"],
            classification_scores["topic_code_accuracy"],classification_deltas["topic_code_accuracy"],med,p95,len(cost_pairs),cost_delta,classification]


def render(out,cfg,calls,rows):
    models=cfg["models"]
    cases=cfg["cases"]
    reference=cfg.get("reference", "B0")
    byslot={r["slot"]:r for r in rows}
    ledger=defaultdict(list)
    for c in calls:
        ledger[c["slot"]].append(c)
    results=[]
    for mid,cid,rep in cfg["plan"]:
        slot=f"{mid}--{cid}--{rep}"
        r=byslot.get(slot,{})
        attempts=ledger[slot]
        actual = sum_known([a.get("cost_usd") for a in attempts])
        combined = sum_known([cost_value(a) for a in attempts])
        status = r.get("status", "INCOMPATIBLE" if not cfg["endpoints"][mid] else "SIN EJECUTAR")
        if not r and attempts:
            status = "RESULTADO PENDIENTE"
        error = r.get("error")
        if not attempts and error in {"PRESUPUESTO", "LÍMITE_COSTE"}:
            status = "SIN EJECUTAR"
        result = dict(model=mid,case=cid,repetition=rep,status=status,error=error,
                      evaluation_error=r.get("evaluation_error"), reconstructed=r.get("reconstructed", False),
                      seconds=r.get("duration_seconds") if attempts else None,reconstructed_seconds=r.get("reconstructed_seconds"),calls=len(attempts),
                      assertions=len(r.get("assertions",[])),cost=actual,cost_with_estimates=combined,
                      cost_type="REAL" if actual is not None else "ESTIMADO/PARCIAL" if combined is not None else "N/D",
                      principal_seconds=sum_known([a.get("seconds") for a in attempts if a["kind"].startswith("principal")]),
                      repair_seconds=sum_known([a.get("seconds") for a in attempts if a["kind"].startswith("reparación")]),
                      quality=r.get("quality"), phases=r.get("phases", []))
        results.append(result)
    total=sum_known([c.get("cost_usd") for c in calls]) if calls else 0
    combined=sum_known([cost_value(c) for c in calls]) if calls else 0
    b.write_json(out/"budget.json",dict(used=len(calls),maximum=cfg["maximum"],remaining=cfg["maximum"]-len(calls)))
    b.write_json(out/"results.json",results)
    b.write_json(out/"quality.json",{r["slot"]:r.get("quality") for r in rows})
    b.write_json(out/"costs.json",dict(actual_usd=total,combined_usd=combined,
                 reported_subtotal=sum(c.get("cost_usd") or 0 for c in calls),
                 estimated_subtotal=sum(c.get("estimated_cost_usd") or 0 for c in calls if c.get("cost_usd") is None),
                 unknown_calls=sum(cost_value(c) is None for c in calls)))
    (out/"calls.jsonl").write_text("".join(json.dumps(c,ensure_ascii=False)+"\n" for c in calls))
    with (out/"results.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=results[0].keys());writer.writeheader();writer.writerows(results)
    comparison=[];times=[];quality=[];prices=[];tokens=[];reliability=[]; phases=[]; outcomes=[]; assessments=[]
    plots=defaultdict(list)
    for mid,m in models.items():
        subset=[r for r in results if r["model"]==mid]
        ok=[r for r in subset if r["status"]=="COMPLETED"]
        paid=[r for r in subset if r["calls"]]
        # Include every attempted result with a known duration, including failures.
        latency=[r["seconds"] for r in paid if r["seconds"] is not None]
        success_latency=[r["seconds"] for r in ok if r["seconds"] is not None]
        attempts=[c for c in calls if c["slot"].startswith(mid+"--")]
        qs=[r["quality"] for r in ok if r.get("quality") is not None]
        scores=[mean([q["extraction"][k] for q in qs]) for k in ("precision","recall","f1")]
        matches=[(r,other) for r in ok for other in results if other["model"]==reference and other["status"]=="COMPLETED" and
                 r["seconds"] is not None and other["seconds"] is not None and not r["reconstructed"] and not other["reconstructed"] and
                 (r["case"],r["repetition"])==(other["case"],other["repetition"])]
        base_mean=mean([o["seconds"] for r,o in matches])
        improvement=100*(1-mean([r["seconds"] for r,o in matches])/base_mean) if base_mean else None
        cost=sum_known([r["cost"] for r in paid])
        combined_cost=sum_known([r["cost_with_estimates"] for r in paid])
        avg=cost/len(paid) if cost is not None else None
        avg_combined=combined_cost/len(paid) if combined_cost is not None else None
        count=sum(r["assertions"] for r in ok)
        med=statistics.median(latency) if latency else None
        comparison.append([mid,m["provider"] or "Automático",m["reasoning_effort"] or "Default",len(paid),len(ok),len(latency),mean(latency),med,b.percentile(latency,.95) if latency else None,min(latency,default=None),max(latency,default=None),mean(success_latency),scores[2],avg,improvement,len(matches)])
        times.append([mid,*[mean([r["seconds"] for r in paid if r["case"]==cid]) for cid in cases],mean(latency)])
        quality.append([mid,len(qs),*scores,*[mean([q["classification"][k] for q in qs]) for k in ("category_accuracy","topic_code_accuracy","evidence_kind_accuracy")],
                        *[mean([q.get("preservation",{}).get(k,{}).get("accuracy") for q in qs]) for k in ("jurisdiction","dates","quantities","negations")],
                        *[mean([q.get("search_hints",{}).get(k) for q in qs]) for k in ("search_keywords","suggested_queries")],len(ok)])
        prices.append([mid,cost,combined_cost,avg,avg_combined,cost/count if cost is not None and count else None,avg*1000 if avg is not None else None,avg*10000 if avg is not None else None])
        inp,output,reason,cached,total_tokens=[sum_known([c.get(k) for c in attempts]) for k in ("prompt_tokens","completion_tokens","reasoning_tokens","cached_tokens","total_tokens")]
        visible=output-reason if output is not None and reason is not None else None
        http_seconds=sum_known([c.get("seconds") for c in attempts])
        tokens.append([mid,inp,output,reason,visible,cached,total_tokens,100*reason/output if output and reason is not None else None,output/http_seconds if output and http_seconds else None])
        reliability.append([mid,len(attempts),len(ok),len(paid)-len(ok),sum(c["kind"]=="reparación" for c in attempts),sum("reintento" in c["kind"] for c in attempts),sum(c.get("error")=="TimeoutError" for c in attempts),sum(bool(p.get("schema_error")) for r in subset for p in r["phases"]),sum(bool(r["evaluation_error"]) for r in subset),sum(r["status"]=="INCOMPATIBLE" for r in subset),sum(r["status"]=="SIN EJECUTAR" for r in subset)])
        for kind in ("principal", "reparación"):
            phase_calls=[c for c in attempts if c["kind"].startswith(kind)]
            phases.append([mid,kind,len(phase_calls),mean([c.get("seconds") for c in phase_calls]),
                           *[sum_known([c.get(key) for c in phase_calls]) for key in ("prompt_tokens","completion_tokens","reasoning_tokens","cached_tokens","cost_usd")],
                           sum_known([cost_value(c) for c in phase_calls])])
        assessments.append(paired_assessment(mid,matches,cases,cfg["endpoints"][mid],reference,cfg.get("acceptance")))
        outcomes.append([mid, len(paid), len(success_latency), mean(success_latency), len(latency)-len(success_latency),
                         mean([r["seconds"] for r in paid if r["status"]!="COMPLETED"]), len(paid)-len(latency)])
        for label,x,y in [('media-mediana',mean(latency),med),('razonamiento-visible',reason,visible),('coste-noticia',1,avg),('calidad-latencia',mean(latency),scores[2]),('coste-latencia',mean(latency),avg)]:
            if x is not None and y is not None: plots[label].append((mid,x,y))
        plots['longitud-tiempo'].extend((mid,len(cases[r["case"]]["news"]),r["seconds"]) for r in paid if r["seconds"] is not None)
    sections=[]
    def add(title, *blocks): sections.append((title, blocks))
    elapsed=(datetime.fromisoformat(cfg["end"])-datetime.fromisoformat(cfg["start"])).total_seconds() if cfg.get("end") else None
    add("Resumen ejecutivo",f"{len(models)} configuraciones · {len(cases)} noticias · {len(calls)}/{cfg['maximum']} llamadas · {sum(x[4] for x in comparison)} generaciones válidas · {sum(x[4] for x in reliability)} reparaciones. Duración de calendario {fmt(elapsed)} s. Coste real total {fmt(total)} USD. Coste incluyendo estimaciones {fmt(combined)} USD.\n\nLa comparación emparejada utiliza únicamente pares exitosos con duración conocida y sin reconstrucción. Las estadísticas globales incluyen los fallos con duración disponible. P95 descriptivo.")
    add("Configuraciones",f"Referencia de comparación: {reference}.",
        table(["ID","Modelo","Proveedor","Reasoning","Instrucciones adicionales","Hash del prompt"],
              [[mid,m["model"],m["provider"] or "Automático",m["reasoning_effort"] or "Default",
                ", ".join(m.get("prompt_sources", [])) or "Prompt de producción",m.get("prompt_hash",cfg.get("prompt"))] for mid,m in models.items()]))
    if cfg.get("acceptance"):
        add("Objetivos del experimento", table(["Criterio","Valor"], list(cfg["acceptance"].items())))
    add("Comparativa global",table("Modelo Proveedor Reasoning N Éxitos N_tiempo Media P50 P95 Min Max Media_éxitos F1 USD/noticia Mejora% Pares".split(),comparison))
    add("Tiempos por noticia",table(["Modelo",*cases,"Media"],times),table(["Modelo","Caso","Rep.","Tiempo","Estado","Error","Reconstruido"],[[r[k] for k in ("model","case","repetition","seconds","status","error","reconstructed")] for r in results]))
    add("Tiempos por resultado",table("Modelo Intentadas N_éxito Media_éxito N_fallo Media_fallo Duración_desconocida".split(),outcomes))
    add("Generación y reparación",table("Modelo Fase Llamadas HTTP_medio Input Output Reasoning Cached Coste_real Coste_real_o_estimado".split(),phases))
    add("Tokens",table("Modelo Input Output Reasoning Visible Cached Total %Reasoning Tokens/s_HTTP".split(),tokens))
    add("Costes en USD",table("Modelo Total_real Total_con_estimaciones Noticia_real Noticia_con_estimaciones Aserción_real 1.000_real 10.000_real".split(),prices))
    add("Calidad GOLD",table("Modelo N_evaluado Precision Recall F1 Categoría Tema Evidencia Jurisdicción Fechas Cantidades Negaciones Keywords Queries V2_válidos".split(),quality),"Métricas heurísticas de extracción. Fechas, cantidades y jurisdicción se calculan sobre coincidencias con GOLD; los tamaños de muestra están en quality.json. Las consultas se evalúan por presencia.")
    add("Calidad GOLD por noticia",table(["Configuración","Caso","Rep.","Estado","F1","Categoría","Tema","Evidencia"],
        [[r["model"],r["case"],r["repetition"],r["status"],(r.get("quality") or {}).get("extraction",{}).get("f1"),
          *[(r.get("quality") or {}).get("classification",{}).get(metric) for metric in ("category_accuracy","topic_code_accuracy","evidence_kind_accuracy")]] for r in results]))
    add("Fiabilidad",table("Modelo Llamadas Éxitos Fallos Reparaciones Reintentos Timeouts Fallos_esquema Errores_evaluación Incompatibles Sin_ejecutar".split(),reliability))
    add("Clasificación preliminar",table("Modelo Pares_GOLD Delta_recall Delta_F1 Categoría Delta_categoría Tema Delta_tema P50 P95 Pares_coste Delta_coste% Clasificación".split(),assessments),"La cobertura requiere pares de todas las noticias seleccionadas. La utilidad de las consultas y la revisión semántica se comprueban manualmente antes de recomendar ampliar pruebas.")
    add("Llamadas",table(["Nº","Slot","Intento","Modelo solicitado","Modelo efectivo","Proveedor solicitado","Proveedor efectivo","Segundos","Input","Output","Reasoning","Coste real","Coste estimado","Estado","Error","Detalle","HTTP"],[[c.get(k) for k in ("number","slot","kind","requested_model","model","requested_provider","provider","seconds","prompt_tokens","completion_tokens","reasoning_tokens","cost_usd","estimated_cost_usd","status","error","error_detail","http_status")] for c in calls]))
    for cid,case in cases.items():
        add("Diferencias semánticas · "+cid,
            f'{len(case["news"])} caracteres · {len(case["news"].split())} palabras.',
            [g["text"] for g in case["assertions"]],
            table(["Ejecución","Aserciones, clasificación y consultas"],[[r["slot"],r["assertions"]] for r in rows if r["slot"].split("--")[1]==cid]))
    add("Cuello de botella","Las mediciones de transporte incluyen la espera del proveedor. TTFT y esfuerzo efectivo N/D. La comparación cambia modelo y ruta conjuntamente. La atomicidad, las inferencias y la utilidad de las consultas requieren revisión humana.")
    (out/"charts").mkdir(exist_ok=True)
    for name in ['media-mediana','longitud-tiempo','razonamiento-visible','coste-noticia','calidad-latencia','coste-latencia']:
        pts=plots[name];svg=['<svg xmlns="http://www.w3.org/2000/svg" width="640" height="320"><rect width="100%" height="100%" fill="white"/>',f'<text x="15" y="24">{name}</text>']
        for label,x,y in pts:
            px=40+490*x/(max(p[1] for p in pts) or 1);py=275-220*y/(max(p[2] for p in pts) or 1)
            svg.append(f'<circle cx="{px}" cy="{py}" r="4"/><text x="{px+5}" y="{py}">{html.escape(label)} ({x:.3g}, {y:.3g})</text>')
        if not pts:svg.append('<text x="20" y="70">Sin observaciones</text>')
        (out/"charts"/(name+".svg")).write_text("".join(svg)+"</svg>")
    add("Gráficos", *sorted((out/"charts").glob("*.svg")))
    md = "# Opción F · Generate Assertions\n\n" + "\n\n".join(
        "## " + title + "\n\n" + "\n\n".join(markdown_block(block) for block in blocks)
        for title, blocks in sections)
    (out/"summary.md").write_text(md, encoding="utf-8")
    (out/"report.html").write_text(render_html(sections, out.name), encoding="utf-8")
