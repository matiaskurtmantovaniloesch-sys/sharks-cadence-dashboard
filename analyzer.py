from datetime import datetime
from collections import defaultdict
from sheets_service import PIPELINE_STAGES, PHASE_MAP, _is_done, _is_lost


def analyze(sheet_data: dict, previous_snapshot: dict | None = None) -> dict:
    summary  = sheet_data.get("summary", {})
    leads    = sheet_data.get("leads", [])
    is_demo  = sheet_data.get("demo", False)

    if not leads:
        return {"totals": {}, "team": {}, "pipeline": {}, "leads": [], "insights": []}

    # ── Totals ────────────────────────────────────────────────
    total_leads    = len(leads)
    total_closed   = sum(1 for l in leads if l["is_closed"])
    total_lost     = sum(1 for l in leads if l["is_lost"])
    total_active   = total_leads - total_closed - total_lost
    conversion_pct = round(total_closed / total_leads * 100, 1) if total_leads else 0

    phase_counts: dict[str, int] = defaultdict(int)
    for l in leads:
        phase_counts[l["phase"]] += 1

    totals = {
        "leads":         summary.get("leads", total_leads),
        "diags":         summary.get("diags", phase_counts.get("Diagnóstico", 0)),
        "proposals":     summary.get("proposals", phase_counts.get("Proposta", 0)),
        "negotiations":  summary.get("negotiations", phase_counts.get("Negociação", 0)),
        "closings":      summary.get("closings", total_closed),
        "losts":         summary.get("losts", total_lost),
        "conversion":    summary.get("conversion", conversion_pct),
        "active":        total_active,
    }

    # ── Pipeline funnel (each stage how many done) ────────────
    stage_done: dict[str, int] = {}
    for _, stage_name in PIPELINE_STAGES:
        stage_done[stage_name] = sum(
            1 for l in leads if _is_done(l["stages"].get(stage_name, ""))
        )

    # ── Team / source attribution ─────────────────────────────
    team: dict[str, dict] = defaultdict(lambda: {
        "leads": [], "total": 0, "closed": 0, "lost": 0,
        "active": 0, "furthest_idx": -1, "avg_progress": 0,
    })
    for lead in leads:
        src = lead["source"] or "Sem Origem"
        t = team[src]
        t["leads"].append(lead)
        t["total"] += 1
        if lead["is_closed"]:
            t["closed"] += 1
        elif lead["is_lost"]:
            t["lost"] += 1
        else:
            t["active"] += 1
        t["furthest_idx"] = max(t["furthest_idx"], lead["furthest_idx"])

    for src, t in team.items():
        t["conversion"] = round(t["closed"] / t["total"] * 100, 1) if t["total"] else 0
        t["avg_progress"] = round(
            sum(l["progress_pct"] for l in t["leads"]) / t["total"], 1
        ) if t["total"] else 0

    # Remove leads list from team dict (too much data for broadcast)
    team_clean = {k: {kk: vv for kk, vv in v.items() if kk != "leads"} for k, v in team.items()}

    # ── Leaderboard ───────────────────────────────────────────
    leaderboard = sorted(
        [{"source": k, **v} for k, v in team_clean.items()],
        key=lambda x: (x["closed"], x["avg_progress"]),
        reverse=True,
    )
    for i, item in enumerate(leaderboard):
        item["rank"] = i + 1

    # ── Insights ─────────────────────────────────────────────
    insights = _generate_insights(totals, leads, team_clean, previous_snapshot)

    return {
        "totals":      totals,
        "stage_done":  stage_done,
        "phase_counts": dict(phase_counts),
        "team":        team_clean,
        "leaderboard": leaderboard,
        "leads":       leads,
        "insights":    insights,
        "generated_at": datetime.now().isoformat(),
    }


def _generate_insights(totals, leads, team, prev) -> list[dict]:
    insights = []
    total = totals.get("leads", 0)
    conv  = totals.get("conversion", 0)
    losts = totals.get("losts", 0)

    # Conversion rate
    if conv >= 20:
        insights.append({"type": "success", "icon": "check", "title": "Conversão Excelente", "message": f"Taxa de {conv}% — acima da média de mercado para B2B."})
    elif conv >= 10:
        insights.append({"type": "info", "icon": "info", "title": "Conversão Moderada", "message": f"Taxa de {conv}%. Identifique onde os leads estão travando."})
    else:
        insights.append({"type": "danger", "icon": "alert", "title": "Conversão Baixa", "message": f"Apenas {conv}% de fechamento. Revisar script e qualificação."})

    # Lost rate
    if total > 0:
        lost_pct = round(losts / total * 100, 1)
        if lost_pct >= 40:
            insights.append({"type": "danger", "icon": "alert", "title": "Alto Volume de Perdas", "message": f"{losts} leads perdidos ({lost_pct}%). Checar estágio de saída."})
        elif lost_pct > 0:
            insights.append({"type": "warning", "icon": "alert", "title": "Leads Perdidos", "message": f"{losts} leads em Lost. Analisar objeções mais frequentes."})

    # Stage where most leads are stuck
    if leads:
        stage_counts: dict[str, int] = {}
        for l in leads:
            if not l["is_lost"] and not l["is_closed"]:
                stage_counts[l["furthest_stage"]] = stage_counts.get(l["furthest_stage"], 0) + 1
        if stage_counts:
            bottleneck = max(stage_counts, key=stage_counts.get)
            cnt = stage_counts[bottleneck]
            insights.append({"type": "warning", "icon": "target", "title": "Gargalo Detectado", "message": f"{cnt} lead(s) parado(s) em '{bottleneck}'. Priorizar follow-up."})

    # Best performer
    if team:
        best = max(team.items(), key=lambda x: x[1]["closed"])
        if best[1]["closed"] > 0:
            insights.append({"type": "success", "icon": "trophy", "title": "Melhor Origem", "message": f"'{best[0]}' gerou {best[1]['closed']} fechamento(s) — conversion de {best[1]['conversion']}%."})

    # Growth vs previous snapshot
    if prev:
        prev_closings = prev.get("totals", {}).get("closings", 0)
        curr_closings = totals.get("closings", 0)
        if curr_closings > prev_closings:
            insights.append({"type": "success", "icon": "trending-up", "title": "Crescimento", "message": f"+{curr_closings - prev_closings} fechamento(s) desde o último snapshot."})

    return insights
