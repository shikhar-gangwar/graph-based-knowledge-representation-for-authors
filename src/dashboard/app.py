"""
Scholarly Knowledge Graph: Research Collaboration Workbench & Recommender Prototype.
Academic Project Title 34: Graph-Based Knowledge Graph for Research Collaboration Analysis.

Provides:
- Clean academic analytics dashboard (light background, deep navy text, blue accents, orange for recommendations).
- SVG Force-Directed Co-Authorship & Recommendation Network Graph with automatic bounding-box fitting.
- Responsive split-pane layout: prominent graph canvas + structured researcher dossier & recommendations.
- Publication-quality empirical figures & analytics tab with interactive lightbox.
- High-precision author search with exact and prefix ranking across 22,185 researchers.
- Ego-network extraction with Newman collaboration weights and triadic closure.
- Prospective collaborator recommendation engine (Hybrid model: 40% Adamic-Adar + 60% Topic Cosine).
"""

import os
import sys
import csv
import json
import math
from collections import defaultdict, Counter
from typing import Optional, List, Dict

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")
FIGURES_DIR = os.path.join(BASE_DIR, "docs", "figures")
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

app = FastAPI(
    title="Scholarly Collaboration Knowledge Graph",
    description="Interactive Scientific Workbench for Academic Project Title 34",
    version="2.3.0"
)

if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# -----------------------------------------------------------------------------
# In-Memory Graph and Metadata Store
# -----------------------------------------------------------------------------
authors_map: Dict[str, Dict] = {}          # author_id -> {name, orcid}
works_map: Dict[str, Dict] = {}            # paper_id -> {title, year, venue_id, citation_count}
institutions_map: Dict[str, Dict] = {}     # institution_id -> {name, country_code, ror}
venues_map: Dict[str, Dict] = {}           # venue_id -> {name}
topics_map: Dict[str, Dict] = {}           # topic_id -> {name, subfield}

author_papers = defaultdict(list)          # author_id -> [paper_id]
paper_authors = defaultdict(list)          # paper_id -> [author_id]
paper_topics = defaultdict(list)           # paper_id -> [topic_id]
author_institutions = defaultdict(set)     # author_id -> set of institution_ids

coauthors = defaultdict(dict)              # u -> {v: {'weight': float, 'papers_count': int}}
author_topic_counter = defaultdict(Counter)# u -> Counter(topic_id)
author_topic_norms: Dict[str, float] = {}  # u -> L2 norm of topic vector

communities_summary: List[Dict] = []
global_stats: Dict = {}

def load_data():
    global communities_summary, global_stats
    print("[Dashboard] Loading processed datasets into memory...")

    # 1. Load entities
    with open(os.path.join(PROCESSED_DIR, "authors.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            authors_map[r["author_id"]] = {
                "author_id": r["author_id"],
                "name": r["name"],
                "orcid": r.get("orcid", "")
            }

    with open(os.path.join(PROCESSED_DIR, "works.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            works_map[r["paper_id"]] = {
                "paper_id": r["paper_id"],
                "title": r["title"],
                "publication_year": int(r["publication_year"]) if r["publication_year"].isdigit() else None,
                "venue_id": r["venue_id"],
                "citation_count": int(r["citation_count"]) if r["citation_count"].isdigit() else 0
            }

    with open(os.path.join(PROCESSED_DIR, "institutions.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            institutions_map[r["institution_id"]] = {
                "institution_id": r["institution_id"],
                "name": r["name"],
                "country_code": r["country_code"],
                "ror": r["ror"]
            }

    with open(os.path.join(PROCESSED_DIR, "venues.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            venues_map[r["venue_id"]] = {"name": r["name"]}

    with open(os.path.join(PROCESSED_DIR, "topics.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            topics_map[r["topic_id"]] = {"name": r["name"], "subfield": r.get("subfield", "")}

    # 2. Load edges
    with open(os.path.join(PROCESSED_DIR, "authorships.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            author_papers[r["author_id"]].append(r["paper_id"])
            paper_authors[r["paper_id"]].append(r["author_id"])

    with open(os.path.join(PROCESSED_DIR, "affiliations.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            author_institutions[r["author_id"]].add(r["institution_id"])

    with open(os.path.join(PROCESSED_DIR, "work_topics.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            paper_topics[r["paper_id"]].append(r["topic_id"])

    # 3. Build co-authorship adjacency
    with open(os.path.join(PROCESSED_DIR, "coauthorship_edges.csv"), "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            u, v = r["author_id_1"], r["author_id_2"]
            w = float(r["weight"])
            cnt = int(r["papers_count"])
            coauthors[u][v] = {"weight": w, "papers_count": cnt}
            coauthors[v][u] = {"weight": w, "papers_count": cnt}

    # 4. Build topic vectors and norms
    for aid, pids in author_papers.items():
        for pid in pids:
            for tid in paper_topics[pid]:
                author_topic_counter[aid][tid] += 1
        sq_sum = sum(c * c for c in author_topic_counter[aid].values())
        author_topic_norms[aid] = math.sqrt(sq_sum) if sq_sum > 0 else 1.0

    # 5. Load community and graph results
    results_path = os.path.join(PROCESSED_DIR, "project_ii_results.json")
    if os.path.exists(results_path):
        with open(results_path, "r", encoding="utf-8") as f:
            p2 = json.load(f)
            global_stats = p2.get("network_topology", {})
            communities_summary = p2.get("top_communities", [])
    
    print(f"[Dashboard] Initialized with {len(authors_map):,} authors, {len(works_map):,} works, {len(coauthors):,} connected nodes.")

load_data()

# -----------------------------------------------------------------------------
# Recommendation & Similarity Helpers
# -----------------------------------------------------------------------------
def compute_topic_cosine(u: str, v: str) -> float:
    tc_u = author_topic_counter.get(u)
    tc_v = author_topic_counter.get(v)
    if not tc_u or not tc_v:
        return 0.0
    if len(tc_u) > len(tc_v):
        tc_u, tc_v = tc_v, tc_u
    dot = sum(cnt * tc_v.get(tid, 0) for tid, cnt in tc_u.items())
    return dot / (author_topic_norms[u] * author_topic_norms[v])

def recommend_collaborators(query_author_id: str, top_k: int = 5):
    if query_author_id not in authors_map:
        raise HTTPException(status_code=404, detail="Author not found")

    existing_coauthors = set(coauthors.get(query_author_id, {}).keys())
    forbidden = existing_coauthors.union({query_author_id})

    candidate_scores = {}
    q_nbrs = coauthors.get(query_author_id, {})

    for nbr, nbr_meta in q_nbrs.items():
        nbr_nbrs = coauthors.get(nbr, {})
        deg_nbr = len(nbr_nbrs)
        inv_log_deg = 1.0 / math.log(max(deg_nbr, 2))
        for cand, cand_meta in nbr_nbrs.items():
            if cand in forbidden:
                continue
            if cand not in candidate_scores:
                candidate_scores[cand] = {
                    "adamic_adar": 0.0,
                    "common_nbrs": set(),
                    "topic_sim": 0.0
                }
            candidate_scores[cand]["adamic_adar"] += inv_log_deg
            candidate_scores[cand]["common_nbrs"].add(nbr)

    q_topics = set(author_topic_counter.get(query_author_id, {}).keys())
    if len(candidate_scores) < 20 and q_topics:
        top_tids = [t for t, _ in author_topic_counter[query_author_id].most_common(2)]
        for other_aid, other_t in author_topic_counter.items():
            if other_aid in forbidden or other_aid in candidate_scores:
                continue
            if any(t in other_t for t in top_tids):
                candidate_scores[other_aid] = {
                    "adamic_adar": 0.0,
                    "common_nbrs": set(),
                    "topic_sim": 0.0
                }
            if len(candidate_scores) >= 50:
                break

    if not candidate_scores:
        return []

    max_aa = max((c["adamic_adar"] for c in candidate_scores.values()), default=1.0)
    if max_aa == 0:
        max_aa = 1.0

    scored_list = []
    for cand, meta in candidate_scores.items():
        meta["topic_sim"] = compute_topic_cosine(query_author_id, cand)
        norm_aa = meta["adamic_adar"] / max_aa
        hybrid_score = 0.40 * norm_aa + 0.60 * meta["topic_sim"]

        shared_tids = list(q_topics.intersection(set(author_topic_counter.get(cand, {}).keys())))
        shared_topic_names = [topics_map.get(t, {}).get("name", t) for t in shared_tids[:3]]
        common_nbr_names = [authors_map.get(a, {}).get("name", a) for a in list(meta["common_nbrs"])[:3]]

        if meta["common_nbrs"] and shared_topic_names:
            rationale = f"Shares {len(meta['common_nbrs'])} mutual co-author(s) and strong alignment in {shared_topic_names[0]}."
        elif meta["common_nbrs"]:
            rationale = f"Connected via mutual collaborator(s): {', '.join(common_nbr_names)}."
        elif shared_topic_names:
            rationale = f"Topical affinity in {', '.join(shared_topic_names)} across disparate research groups."
        else:
            rationale = "Prospective alignment based on research network trajectory."

        cand_info = authors_map.get(cand, {})
        cand_inst_ids = author_institutions.get(cand, set())
        inst_name = institutions_map.get(list(cand_inst_ids)[0], {}).get("name", "Independent / Unaffiliated") if cand_inst_ids else "Independent / Unaffiliated"

        scored_list.append({
            "author_id": cand,
            "name": cand_info.get("name", cand),
            "institution": inst_name,
            "hybrid_score": round(hybrid_score, 4),
            "topic_similarity": round(meta["topic_sim"], 4),
            "adamic_adar_score": round(meta["adamic_adar"], 4),
            "common_collaborators_count": len(meta["common_nbrs"]),
            "common_collaborators": common_nbr_names,
            "shared_topics": shared_topic_names,
            "recommendation_rationale": rationale
        })

    scored_list.sort(key=lambda x: x["hybrid_score"], reverse=True)
    return scored_list[:top_k]

# -----------------------------------------------------------------------------
# REST API Endpoints
# -----------------------------------------------------------------------------
@app.get("/api/stats")
def get_stats():
    total_cits = sum(w.get("citation_count", 0) for w in works_map.values())
    return {
        "status": "operational",
        "dataset_name": "OpenAlex AI/ML 2016-2025 Corpus (Impact-Stratified)",
        "total_works": len(works_map),
        "total_authors": len(authors_map),
        "total_institutions": len(institutions_map),
        "total_venues": len(venues_map),
        "total_topics": len(topics_map),
        "total_citations": total_cits,
        "active_coauthorship_nodes": len(coauthors),
        "network_topology": global_stats
    }

@app.get("/api/search")
def search_authors(q: str = Query(..., min_length=2)):
    q_lower = q.lower().strip()
    matches = []
    for aid, a in authors_map.items():
        name_lower = a["name"].lower()
        if q_lower in name_lower:
            inst_ids = author_institutions.get(aid, set())
            inst_name = institutions_map.get(list(inst_ids)[0], {}).get("name", "Independent / Unaffiliated") if inst_ids else "Independent / Unaffiliated"
            p_count = len(author_papers.get(aid, []))
            exact = 1 if name_lower == q_lower else 0
            prefix = 1 if name_lower.startswith(q_lower) else 0
            word_prefix = 1 if any(w.startswith(q_lower) for w in name_lower.split()) else 0
            matches.append({
                "author_id": aid,
                "name": a["name"],
                "paper_count": p_count,
                "institution": inst_name,
                "_rank": (exact, prefix, word_prefix, p_count)
            })
    matches.sort(key=lambda x: x["_rank"], reverse=True)
    results = [{k: v for k, v in m.items() if k != "_rank"} for m in matches[:15]]
    return {"query": q, "count": len(results), "results": results}

@app.get("/api/authors/{author_id}")
def get_author_profile(author_id: str):
    if author_id not in authors_map:
        raise HTTPException(status_code=404, detail="Author ID not found")

    a = authors_map[author_id]
    inst_ids = author_institutions.get(author_id, set())
    inst_names = [institutions_map.get(i, {}).get("name", i) for i in inst_ids]

    pids = author_papers.get(author_id, [])
    paper_list = []
    total_citations = 0
    for pid in pids:
        w = works_map.get(pid, {})
        cits = w.get("citation_count", 0)
        total_citations += cits
        v_name = venues_map.get(w.get("venue_id"), {}).get("name", "Academic Venue")
        paper_list.append({
            "paper_id": pid,
            "title": w.get("title", "Untitled Work"),
            "year": w.get("publication_year"),
            "venue": v_name,
            "citations": cits
        })
    paper_list.sort(key=lambda x: (x["year"] or 0, x["citations"]), reverse=True)

    t_counts = author_topic_counter.get(author_id, Counter())
    top_topics = [{"topic_id": tid, "name": topics_map.get(tid, {}).get("name", tid), "count": cnt}
                  for tid, cnt in t_counts.most_common(6)]

    q_nbrs = coauthors.get(author_id, {})
    coauthor_list = []
    for nbr, meta in q_nbrs.items():
        nbr_info = authors_map.get(nbr, {})
        nbr_inst_ids = author_institutions.get(nbr, set())
        nbr_inst_name = institutions_map.get(list(nbr_inst_ids)[0], {}).get("name", "Independent / Unaffiliated") if nbr_inst_ids else "Independent / Unaffiliated"
        coauthor_list.append({
            "author_id": nbr,
            "name": nbr_info.get("name", nbr),
            "institution": nbr_inst_name,
            "weight": round(meta["weight"], 3),
            "papers_count": meta["papers_count"]
        })
    coauthor_list.sort(key=lambda x: x["weight"], reverse=True)

    return {
        "author_id": author_id,
        "name": a["name"],
        "orcid": a.get("orcid", ""),
        "paper_count": len(pids),
        "total_citations": total_citations,
        "institutions": inst_names if inst_names else ["Independent / Unaffiliated"],
        "topics": top_topics,
        "collaborator_count": len(coauthor_list),
        "collaborators": coauthor_list[:25],
        "papers": paper_list
    }

@app.get("/api/authors/{author_id}/graph")
def get_author_graph(author_id: str):
    if author_id not in authors_map:
        raise HTTPException(status_code=404, detail="Author ID not found")

    q_info = authors_map[author_id]
    q_inst = list(author_institutions.get(author_id, set()))
    q_inst_name = institutions_map.get(q_inst[0], {}).get("name", "Independent / Unaffiliated") if q_inst else "Independent / Unaffiliated"

    nodes = [{
        "id": author_id,
        "label": q_info["name"],
        "group": "query",
        "institution": q_inst_name,
        "paper_count": len(author_papers.get(author_id, [])),
        "val": 24
    }]
    node_ids = {author_id}
    links = []

    q_nbrs = coauthors.get(author_id, {})
    sorted_nbrs = sorted(q_nbrs.items(), key=lambda x: x[1]["weight"], reverse=True)[:20]

    for nbr_id, meta in sorted_nbrs:
        nbr_info = authors_map.get(nbr_id, {})
        nbr_inst = list(author_institutions.get(nbr_id, set()))
        nbr_inst_name = institutions_map.get(nbr_inst[0], {}).get("name", "Independent / Unaffiliated") if nbr_inst else "Independent / Unaffiliated"
        w = meta["weight"]
        nodes.append({
            "id": nbr_id,
            "label": nbr_info.get("name", nbr_id),
            "group": "coauthor",
            "institution": nbr_inst_name,
            "weight": round(w, 3),
            "papers_count": meta["papers_count"],
            "val": max(10, min(20, int(9 + w * 2.2)))
        })
        node_ids.add(nbr_id)
        links.append({
            "source": author_id,
            "target": nbr_id,
            "weight": round(w, 3),
            "papers_count": meta["papers_count"],
            "type": "coauthor"
        })

    coauthor_set = set(node_ids) - {author_id}
    for u in coauthor_set:
        u_nbrs = coauthors.get(u, {})
        for v in coauthor_set:
            if u < v and v in u_nbrs:
                w_uv = u_nbrs[v]["weight"]
                links.append({
                    "source": u,
                    "target": v,
                    "weight": round(w_uv, 3),
                    "papers_count": u_nbrs[v]["papers_count"],
                    "type": "inter_coauthor"
                })

    recs = recommend_collaborators(author_id, top_k=5)
    for r in recs:
        r_id = r["author_id"]
        if r_id not in node_ids:
            nodes.append({
                "id": r_id,
                "label": r["name"],
                "group": "recommended",
                "institution": r["institution"],
                "hybrid_score": r["hybrid_score"],
                "topic_similarity": r["topic_similarity"],
                "adamic_adar_score": r["adamic_adar_score"],
                "rationale": r["recommendation_rationale"],
                "val": 16
            })
            node_ids.add(r_id)

        links.append({
            "source": author_id,
            "target": r_id,
            "score": r["hybrid_score"],
            "type": "recommended"
        })

    return {
        "query_author_id": author_id,
        "nodes": nodes,
        "links": links
    }

@app.get("/api/authors/{author_id}/recommendations")
def get_author_recommendations(author_id: str, k: int = 5):
    bounded_k = max(0, min(k, 50))
    return {
        "query_author_id": author_id,
        "query_author_name": authors_map.get(author_id, {}).get("name", author_id),
        "recommendations": recommend_collaborators(author_id, top_k=bounded_k)
    }

@app.get("/api/communities")
def get_communities():
    return {
        "count": len(communities_summary),
        "communities": communities_summary
    }

ALLOWED_FIG_EXTS = {".png", ".jpg", ".jpeg", ".svg", ".webp"}

@app.get("/api/figures/{figure_name}")
def get_figure(figure_name: str):
    safe_name = os.path.basename(figure_name)
    ext = os.path.splitext(safe_name)[1].lower()
    if ext not in ALLOWED_FIG_EXTS:
        raise HTTPException(status_code=404, detail="Invalid figure extension or resource type")
    
    fig_path = os.path.join(FIGURES_DIR, safe_name)
    if not os.path.isfile(fig_path):
        raise HTTPException(status_code=404, detail="Figure not found")
    return FileResponse(fig_path)

# -----------------------------------------------------------------------------
# Clean, Professional Scientific Single-Page Application (HTML/SVG Engine)
# Responsive Layout, Auto-Fitted SVG Graph, Clean Navy/White Palette, Blue Action Buttons
# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
# Clean, Professional Scientific Single-Page Application (HTML/SVG Engine)
# Responsive Layout, Auto-Fitted SVG Graph, Bright / Dark Mode Theme System
# -----------------------------------------------------------------------------
# -----------------------------------------------------------------------------
# Clean, Professional Scientific Single-Page Application (HTML/SVG Engine)
# Responsive Layout, Auto-Fitted SVG Graph, Bright / Dark Mode Theme System
# -----------------------------------------------------------------------------
HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ScholarlyKG — Research Collaboration Analytics</title>
  
  <!-- Local Three.js & OrbitControls with CDN fallback -->
  <script src="/static/three.min.js"></script>
  <script src="/static/OrbitControls.js"></script>
  <script>
    if (typeof THREE === 'undefined') {
      document.write('<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"><\/script>');
      document.write('<script src="https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js"><\/script>');
    }
  </script>

  <style>
    /* Theme Variables: Light Mode (Default) */
    :root, [data-theme="light"] {
      --bg-body: #f8fafc;
      --bg-surface: #ffffff;
      --bg-subtle: #f1f5f9;
      --bg-accent-light: #eff6ff;
      --border-subtle: #e2e8f0;
      --border-accent: #cbd5e1;
      --border-focus: #2563eb;
      --color-primary: #2563eb;
      --color-primary-hover: #1d4ed8;
      --color-primary-active: #1e40af;
      --color-orange: #ea580c;
      --color-orange-light: #fff7ed;
      --color-orange-border: #fed7aa;
      --color-teal: #059669;
      --color-teal-light: #ecfdf5;
      --color-navy: #0f172a;
      --color-slate: #334155;
      --color-muted: #64748b;
      --canvas-bg: #f8fafc;
      --grid-dot: #cbd5e1;
      --node-label-stroke: #ffffff;
      --edge-coauthor: #64748b;
      --edge-inter: #cbd5e1;
      --edge-rec: #ea580c;
      --card-glass-bg: rgba(255, 255, 255, 0.92);
      --card-glass-border: var(--border-subtle);
      --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);
      --shadow-md: 0 4px 6px -1px rgba(15, 23, 42, 0.08), 0 2px 4px -2px rgba(15, 23, 42, 0.05);
      --shadow-lg: 0 10px 15px -3px rgba(15, 23, 42, 0.1), 0 4px 6px -4px rgba(15, 23, 42, 0.05);
      --theme-toggle-bg: #f1f5f9;
      --theme-toggle-border: #cbd5e1;
      --meter-bg: #e2e8f0;
    }

    /* Theme Variables: Dark Mode */
    [data-theme="dark"] {
      --bg-body: #080c16;
      --bg-surface: #0f172a;
      --bg-subtle: #1e293b;
      --bg-accent-light: rgba(59, 130, 246, 0.14);
      --border-subtle: #1e293b;
      --border-accent: #334155;
      --border-focus: #3b82f6;
      --color-primary: #3b82f6;
      --color-primary-hover: #60a5fa;
      --color-primary-active: #2563eb;
      --color-orange: #f97316;
      --color-orange-light: rgba(249, 115, 22, 0.14);
      --color-orange-border: rgba(249, 115, 22, 0.35);
      --color-teal: #10b981;
      --color-teal-light: rgba(16, 185, 129, 0.14);
      --color-navy: #f8fafc;
      --color-slate: #cbd5e1;
      --color-muted: #94a3b8;
      --canvas-bg: #070b14;
      --grid-dot: #1e293b;
      --node-label-stroke: #090d16;
      --edge-coauthor: #64748b;
      --edge-inter: #334155;
      --edge-rec: #f97316;
      --card-glass-bg: rgba(15, 23, 42, 0.88);
      --card-glass-border: rgba(51, 65, 85, 0.65);
      --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.4);
      --shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.5);
      --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.6);
      --theme-toggle-bg: #1e293b;
      --theme-toggle-border: #334155;
      --meter-bg: #1e293b;
    }

    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    }

    body {
      background-color: var(--bg-body);
      color: var(--color-navy);
      height: 100vh;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      -webkit-font-smoothing: antialiased;
      transition: background-color 0.25s ease, color 0.25s ease;
    }

    ::-webkit-scrollbar { width: 6px; height: 6px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: var(--border-accent); border-radius: 4px; }
    ::-webkit-scrollbar-thumb:hover { background: var(--color-muted); }

    /* Buttons */
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      font-size: 12px;
      font-weight: 600;
      padding: 6px 12px;
      border-radius: 6px;
      border: none;
      cursor: pointer;
      transition: all 0.15s ease;
      white-space: nowrap;
      text-decoration: none;
    }
    .btn-primary {
      background-color: var(--color-primary);
      color: #ffffff;
    }
    .btn-primary:hover {
      background-color: var(--color-primary-hover);
    }
    .btn-outline {
      background-color: transparent;
      border: 1px solid var(--border-accent);
      color: var(--color-slate);
    }
    .btn-outline:hover {
      background-color: var(--bg-subtle);
      border-color: var(--border-focus);
      color: var(--color-primary);
    }
    .btn-sm {
      padding: 4px 9px;
      font-size: 11px;
      border-radius: 5px;
    }

    /* Header */
    header {
      height: 56px;
      background: var(--bg-surface);
      border-bottom: 1px solid var(--border-subtle);
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 0 18px;
      z-index: 20;
      box-shadow: var(--shadow-sm);
      transition: background-color 0.25s ease, border-color 0.25s ease;
    }
    .brand-area {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .brand-logo {
      width: 32px;
      height: 32px;
      border-radius: 8px;
      background: linear-gradient(135deg, #2563eb, #7c3aed);
      display: flex;
      align-items: center;
      justify-content: center;
      color: #ffffff;
      font-weight: 800;
      font-size: 16px;
      box-shadow: 0 2px 4px rgba(37, 99, 235, 0.3);
    }
    .brand-title {
      font-size: 16px;
      font-weight: 700;
      color: var(--color-navy);
      letter-spacing: -0.3px;
    }
    .brand-subtitle {
      font-size: 11px;
      color: var(--color-muted);
      font-weight: 500;
    }

    /* Search Area */
    .search-wrapper {
      position: relative;
      width: 380px;
    }
    .search-input-group {
      display: flex;
      align-items: center;
      background: var(--bg-subtle);
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      padding: 2px 4px 2px 10px;
      transition: all 0.2s ease;
    }
    .search-input-group:focus-within {
      background: var(--bg-surface);
      border-color: var(--border-focus);
      box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15);
    }
    .search-icon {
      color: var(--color-muted);
      margin-right: 6px;
      font-size: 13px;
    }
    .search-input {
      border: none;
      background: transparent;
      color: var(--color-navy);
      font-size: 13px;
      width: 100%;
      outline: none;
      padding: 5px 0;
    }
    .search-shortcut {
      font-size: 10px;
      background: var(--bg-surface);
      border: 1px solid var(--border-subtle);
      color: var(--color-muted);
      padding: 2px 6px;
      border-radius: 4px;
      margin-right: 6px;
      font-family: ui-monospace, monospace;
    }
    .search-dropdown {
      position: absolute;
      top: 100%;
      left: 0;
      right: 0;
      margin-top: 6px;
      background: var(--bg-surface);
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      box-shadow: var(--shadow-lg);
      max-height: 320px;
      overflow-y: auto;
      display: none;
      z-index: 50;
    }
    .search-item {
      padding: 8px 12px;
      cursor: pointer;
      border-bottom: 1px solid var(--border-subtle);
      display: flex;
      flex-direction: column;
      gap: 2px;
      transition: background 0.15s ease;
    }
    .search-item:last-child { border-bottom: none; }
    .search-item:hover, .search-item.selected {
      background: var(--bg-accent-light);
    }
    .search-item-name {
      font-size: 13px;
      font-weight: 600;
      color: var(--color-navy);
    }
    .search-item-meta {
      font-size: 11px;
      color: var(--color-muted);
    }

    /* Header Right Actions */
    .header-actions {
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .theme-toggle-btn {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 10px;
      border-radius: 6px;
      border: 1px solid var(--theme-toggle-border);
      background: var(--theme-toggle-bg);
      color: var(--color-slate);
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s ease;
    }
    .theme-toggle-btn:hover {
      border-color: var(--border-focus);
      color: var(--color-primary);
    }
    .stats-pill {
      display: flex;
      align-items: center;
      gap: 10px;
      font-size: 11px;
      color: var(--color-muted);
      background: var(--bg-subtle);
      padding: 4px 10px;
      border-radius: 6px;
      border: 1px solid var(--border-subtle);
    }
    .stats-pill strong { color: var(--color-navy); }

    /* Workbench Main Layout */
    .workbench {
      display: flex;
      flex: 1;
      height: calc(100vh - 56px);
      overflow: hidden;
      background: var(--bg-body);
    }

    /* Left Graph Canvas Area (62% wide) */
    .graph-pane {
      flex: 62;
      position: relative;
      background: var(--canvas-bg);
      border-right: 1px solid var(--border-subtle);
      display: flex;
      flex-direction: column;
      overflow: hidden;
      min-width: 0;
      min-height: 480px;
      height: 100%;
      transition: background-color 0.25s ease;
    }

    /* Graph Toolbar */
    .graph-toolbar {
      position: absolute;
      top: 12px;
      left: 14px;
      z-index: 10;
      display: flex;
      align-items: center;
      gap: 6px;
      background: var(--card-glass-bg);
      backdrop-filter: blur(10px);
      padding: 6px 10px;
      border: 1px solid var(--card-glass-border);
      border-radius: 8px;
      box-shadow: var(--shadow-sm);
      transition: all 0.25s ease;
    }
    .graph-title { font-size: 13px; font-weight: 700; color: var(--color-navy); margin-right: 4px; }

    /* View Switcher: 3D Universe vs 2D Canvas */
    .view-switch {
      display: inline-flex;
      background: var(--bg-subtle);
      border: 1px solid var(--border-subtle);
      border-radius: 7px;
      padding: 2px;
      gap: 2px;
      margin-right: 6px;
    }
    .switch-btn {
      padding: 4px 9px;
      font-size: 11px;
      font-weight: 700;
      border-radius: 5px;
      border: none;
      background: transparent;
      color: var(--color-muted);
      cursor: pointer;
      transition: all 0.15s ease;
      display: flex;
      align-items: center;
      gap: 4px;
    }
    .switch-btn:hover { color: var(--color-navy); }
    .switch-btn.active {
      background: var(--color-primary);
      color: #ffffff;
      box-shadow: 0 1px 3px rgba(37, 99, 235, 0.4);
    }

    /* 3D WebGL Canvas */
    #threeCanvas {
      position: absolute;
      top: 0;
      left: 0;
      width: 100%;
      height: 100%;
      outline: none;
      display: block;
      cursor: grab;
    }
    #threeCanvas:active { cursor: grabbing; }

    /* Floating 3D HUD Overlay */
    .three-hud {
      position: absolute;
      bottom: 14px;
      right: 14px;
      z-index: 12;
      display: flex;
      gap: 6px;
      background: var(--card-glass-bg);
      backdrop-filter: blur(10px);
      padding: 5px 8px;
      border: 1px solid var(--card-glass-border);
      border-radius: 8px;
      box-shadow: var(--shadow-md);
      transition: all 0.25s ease;
    }
    .hud-btn {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 4px 9px;
      font-size: 11px;
      font-weight: 600;
      border-radius: 5px;
      border: 1px solid var(--border-subtle);
      background: var(--bg-surface);
      color: var(--color-slate);
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .hud-btn:hover {
      background: var(--bg-subtle);
      color: var(--color-primary);
      border-color: var(--border-focus);
    }
    .hud-btn.active {
      background: var(--color-primary);
      color: #ffffff;
      border-color: var(--color-primary);
    }

    /* 2D SVG Canvas */
    #networkSvg {
      width: 100%;
      height: 100%;
      min-height: 480px;
      flex: 1;
      display: none;
      cursor: grab;
      background: var(--canvas-bg);
      touch-action: none;
      transition: background-color 0.25s ease;
    }
    #networkSvg:active { cursor: grabbing; }

    /* SVG Graph Elements Styling */
    .node-element {
      transition: opacity 0.2s ease;
      cursor: pointer;
    }
    .node-element:hover circle {
      stroke-width: 4px;
      filter: drop-shadow(0 3px 6px rgba(0, 0, 0, 0.25));
    }
    .node-label {
      font-size: 11px;
      font-weight: 600;
      fill: var(--color-navy);
      text-anchor: middle;
      pointer-events: none;
      user-select: none;
      paint-order: stroke;
      stroke: var(--node-label-stroke);
      stroke-width: 3.5px;
      stroke-linecap: round;
      stroke-linejoin: round;
      transition: fill 0.25s ease, stroke 0.25s ease;
    }
    .node-label-query {
      font-weight: 800;
      font-size: 12px;
      fill: var(--color-primary);
      stroke-width: 4px;
    }

    /* Ego-Focus Highlighting */
    .node-dimmed { opacity: 0.15 !important; }
    .link-dimmed { opacity: 0.08 !important; }
    .node-highlight circle { stroke: var(--color-primary) !important; stroke-width: 4.5px !important; }
    .link-highlight { stroke: var(--color-primary) !important; stroke-width: 3.5px !important; opacity: 1 !important; }

    .link-element {
      transition: opacity 0.2s ease, stroke-width 0.2s ease;
      cursor: pointer;
    }
    .link-element:hover { stroke-width: 4px !important; stroke: var(--color-primary) !important; }

    /* Graph Legend */
    .graph-legend {
      position: absolute;
      bottom: 14px;
      left: 14px;
      z-index: 10;
      background: var(--card-glass-bg);
      backdrop-filter: blur(10px);
      padding: 8px 12px;
      border: 1px solid var(--card-glass-border);
      border-radius: 8px;
      font-size: 11px;
      display: flex;
      flex-direction: column;
      gap: 5px;
      box-shadow: var(--shadow-sm);
      color: var(--color-slate);
      transition: all 0.25s ease;
    }
    .legend-row { display: flex; align-items: center; gap: 8px; }
    .legend-dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
    .legend-line { width: 14px; height: 2px; flex-shrink: 0; }

    /* Interactive Graph Tooltip */
    #svgTooltip {
      position: fixed;
      display: none;
      background: rgba(15, 23, 42, 0.95);
      color: #ffffff;
      backdrop-filter: blur(8px);
      border-radius: 6px;
      padding: 9px 12px;
      font-size: 12px;
      line-height: 1.4;
      pointer-events: none;
      z-index: 100;
      box-shadow: var(--shadow-lg);
      max-width: 290px;
      border: 1px solid rgba(255, 255, 255, 0.15);
      transition: opacity 0.15s ease;
    }

    /* Right Sidebar Area (38% wide) */
    .sidebar-pane {
      flex: 38;
      display: flex;
      flex-direction: column;
      background: var(--bg-surface);
      border-left: 1px solid var(--border-subtle);
      overflow: hidden;
      min-width: 340px;
      transition: background-color 0.25s ease, border-color 0.25s ease;
    }

    .sidebar-tabs {
      display: flex;
      border-bottom: 1px solid var(--border-subtle);
      background: var(--bg-subtle);
      padding: 0 12px;
      gap: 4px;
      flex-shrink: 0;
      transition: background-color 0.25s ease;
    }
    .tab-item {
      padding: 10px 14px;
      font-size: 12px;
      font-weight: 600;
      color: var(--color-muted);
      border: none;
      background: transparent;
      cursor: pointer;
      border-bottom: 2px solid transparent;
      transition: all 0.15s ease;
      white-space: nowrap;
    }
    .tab-item:hover { color: var(--color-navy); }
    .tab-item.active { color: var(--color-primary); border-bottom-color: var(--color-primary); background: var(--bg-surface); }

    .sidebar-content {
      flex: 1;
      overflow-y: auto;
      padding: 18px;
    }

    /* Researcher Dossier View */
    .dossier-header { margin-bottom: 16px; }
    .dossier-name { font-size: 19px; font-weight: 800; color: var(--color-navy); letter-spacing: -0.4px; }
    .dossier-affiliation { font-size: 12px; color: var(--color-muted); margin-top: 4px; line-height: 1.4; }

    .dossier-metrics {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 10px;
      margin-bottom: 20px;
    }
    .metric-card {
      background: var(--bg-subtle);
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      padding: 10px;
      text-align: center;
      transition: all 0.2s ease;
    }
    .metric-value { font-size: 18px; font-weight: 800; color: var(--color-primary); line-height: 1.2; }
    .metric-label { font-size: 10px; font-weight: 600; color: var(--color-muted); text-transform: uppercase; margin-top: 3px; letter-spacing: 0.5px; }

    .section-title {
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.6px;
      color: var(--color-muted);
      margin: 18px 0 10px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }

    .topic-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-bottom: 16px;
    }
    .topic-badge {
      font-size: 11px;
      background: var(--bg-accent-light);
      color: var(--color-primary);
      padding: 4px 9px;
      border-radius: 6px;
      border: 1px solid var(--border-subtle);
      font-weight: 500;
    }

    /* Clean Co-Authors Table */
    .table-container {
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      overflow: hidden;
      margin-bottom: 20px;
      background: var(--bg-surface);
    }
    .table-container table {
      width: 100%;
      border-collapse: collapse;
      font-size: 12px;
      text-align: left;
    }
    .table-container th {
      background: var(--bg-subtle);
      padding: 8px 12px;
      font-size: 11px;
      font-weight: 700;
      color: var(--color-muted);
      border-bottom: 1px solid var(--border-subtle);
    }
    .table-container td {
      padding: 9px 12px;
      border-bottom: 1px solid var(--border-subtle);
      color: var(--color-slate);
    }
    .table-container tr:last-child td { border-bottom: none; }
    .table-container tr:hover td { background: var(--bg-subtle); }

    /* React-Style Prospective Recommendations Cards */
    .rec-card {
      border: 1px solid var(--border-subtle);
      border-radius: 10px;
      padding: 14px;
      margin-bottom: 12px;
      background: var(--bg-surface);
      box-shadow: var(--shadow-sm);
      transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .rec-card:hover {
      border-color: var(--color-orange);
      box-shadow: 0 4px 12px rgba(234, 88, 12, 0.12);
      transform: translateY(-1px);
    }
    .rec-header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      margin-bottom: 6px;
    }
    .rec-author-name {
      font-size: 14px;
      font-weight: 700;
      color: var(--color-navy);
      cursor: pointer;
    }
    .rec-author-name:hover { color: var(--color-orange); }
    .rec-author-affil {
      font-size: 11px;
      color: var(--color-muted);
      margin-top: 2px;
    }
    .rec-score-badge {
      background: var(--color-orange-light);
      color: var(--color-orange);
      border: 1px solid var(--color-orange-border);
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 999px;
      white-space: nowrap;
    }

    /* Dual-Metric Progress Meters */
    .rec-meter-container {
      display: flex;
      flex-direction: column;
      gap: 5px;
      margin: 10px 0;
      background: var(--bg-subtle);
      padding: 8px 10px;
      border-radius: 6px;
      border: 1px solid var(--border-subtle);
    }
    .rec-meter-row {
      display: flex;
      flex-direction: column;
      gap: 3px;
    }
    .rec-meter-header {
      display: flex;
      justify-content: space-between;
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.4px;
      color: var(--color-muted);
    }
    .rec-meter-track {
      height: 6px;
      background: var(--meter-bg);
      border-radius: 999px;
      overflow: hidden;
    }
    .rec-meter-fill {
      height: 100%;
      border-radius: 999px;
      transition: width 0.6s cubic-bezier(0.16, 1, 0.3, 1);
    }
    .meter-fill-topic {
      background: linear-gradient(90deg, #3b82f6, #8b5cf6);
    }
    .meter-fill-network {
      background: linear-gradient(90deg, #10b981, #06b6d4);
    }

    .rec-rationale {
      font-size: 12px;
      color: var(--color-slate);
      line-height: 1.4;
      margin: 8px 0;
    }
    .rec-footer {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-top: 10px;
      padding-top: 8px;
      border-top: 1px solid var(--border-subtle);
    }

    /* Publication Figures Grid */
    .figures-grid {
      display: grid;
      grid-template-columns: 1fr;
      gap: 14px;
    }
    .figure-card {
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      overflow: hidden;
      background: var(--bg-surface);
      cursor: pointer;
      transition: all 0.2s ease;
    }
    .figure-card:hover {
      border-color: var(--border-focus);
      box-shadow: var(--shadow-md);
      transform: translateY(-2px);
    }
    .figure-thumb {
      width: 100%;
      height: 160px;
      object-fit: cover;
      display: block;
      border-bottom: 1px solid var(--border-subtle);
      background: var(--bg-subtle);
    }
    .figure-info {
      padding: 10px 12px;
    }
    .figure-title { font-size: 13px; font-weight: 700; color: var(--color-navy); margin-bottom: 3px; }
    .figure-desc { font-size: 11px; color: var(--color-muted); line-height: 1.35; }

    /* Lightbox Modal */
    #figModal {
      position: fixed;
      top: 0; left: 0; right: 0; bottom: 0;
      background: rgba(0, 0, 0, 0.75);
      backdrop-filter: blur(8px);
      z-index: 100;
      display: none;
      align-items: center;
      justify-content: center;
      padding: 24px;
    }
    .modal-box {
      background: var(--bg-surface);
      border-radius: 12px;
      max-width: 900px;
      width: 100%;
      max-height: 90vh;
      overflow-y: auto;
      padding: 18px;
      position: relative;
      box-shadow: var(--shadow-lg);
      border: 1px solid var(--border-subtle);
    }
    .modal-close {
      position: absolute;
      top: 12px; right: 14px;
      background: var(--bg-subtle);
      border: 1px solid var(--border-subtle);
      color: var(--color-navy);
      width: 28px; height: 28px;
      border-radius: 50%;
      font-size: 16px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    /* Communities List */
    .community-card {
      border: 1px solid var(--border-subtle);
      border-radius: 8px;
      padding: 12px;
      margin-bottom: 10px;
      background: var(--bg-surface);
      transition: all 0.15s ease;
    }
    .community-card:hover {
      border-color: var(--border-focus);
      box-shadow: var(--shadow-sm);
    }
    .comm-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
    .comm-title { font-size: 13px; font-weight: 700; color: var(--color-navy); }
    .comm-stats { font-size: 11px; color: var(--color-muted); }
    .comm-leaders { font-size: 12px; color: var(--color-slate); margin-bottom: 4px; }
    .comm-topics { font-size: 11px; color: var(--color-muted); }

    /* Responsive adjustments */
    @media (max-width: 900px) {
      .workbench { flex-direction: column; overflow-y: auto; }
      .graph-pane { flex: none; height: 500px; }
      .sidebar-pane { flex: none; height: auto; min-width: 100%; }
    }
  </style>
</head>
<body>

  <!-- Application Header -->
  <header>
    <div class="brand-area">
      <div class="brand-logo">G</div>
      <div>
        <div class="brand-title">ScholarlyKG</div>
        <div class="brand-subtitle">Research Collaboration Workbench &amp; 3D Knowledge Universe</div>
      </div>
    </div>

    <!-- Live Author Search Bar -->
    <div class="search-wrapper">
      <div class="search-input-group">
        <span class="search-icon">🔍</span>
        <input type="text" id="authorSearchInput" class="search-input" placeholder="Search researcher name (e.g. Luke Zettlemoyer)..." autocomplete="off" />
        <span class="search-shortcut">/</span>
        <button class="btn btn-primary btn-sm" onclick="triggerSearch()">Search</button>
      </div>
      <div id="searchDropdown" class="search-dropdown"></div>
    </div>

    <div class="header-actions">
      <!-- Bright / Dark Mode Switch -->
      <button class="theme-toggle-btn" id="themeToggleBtn" onclick="toggleTheme()" title="Toggle Theme (Bright / Dark)">
        <span id="themeIcon">🌙</span>
        <span id="themeLabel">Dark</span>
      </button>

      <div class="stats-pill" id="globalStatsPill">
        <span>Works: <strong>4,989</strong></span>
        <span>Authors: <strong>22,185</strong></span>
        <span>Edges: <strong>221,903</strong></span>
        <span>Giant Comp: <strong>67.5%</strong></span>
      </div>
    </div>
  </header>

  <!-- Workbench Main View -->
  <div class="workbench">

    <!-- Left Graph Canvas Area -->
    <div class="graph-pane" id="graphContainer">
      <div class="graph-toolbar">
        <span class="graph-title" id="networkTitleText">Ego-Network Graph</span>
        
        <!-- Segmented 3D / 2D Switch -->
        <div class="view-switch">
          <button class="switch-btn active" id="btnView3D" onclick="switchGraphMode('3d')" title="Switch to 3D Orbit Universe View">
            🪐 3D Universe
          </button>
          <button class="switch-btn" id="btnView2D" onclick="switchGraphMode('2d')" title="Switch to 2D Physics Canvas">
            📄 2D Canvas
          </button>
        </div>

        <button class="btn btn-primary btn-sm" onclick="zoomIn()" title="Zoom In (+)">Zoom In (+)</button>
        <button class="btn btn-primary btn-sm" onclick="zoomOut()" title="Zoom Out (−)">Zoom Out (−)</button>
        <button class="btn btn-primary btn-sm" onclick="fitView()" title="Fit view to graph (F)">Fit to View</button>
        <button class="btn btn-primary btn-sm" onclick="toggleRecommendations(this)" id="toggleRecBtn" title="Toggle prospective recommendations (R)">Toggle Recommendations</button>
        <button class="btn btn-outline btn-sm" onclick="resetLayout()" title="Reset / re-center camera">Reset</button>
        <span style="font-size: 11px; color: var(--color-muted); font-family: ui-monospace, SFMono-Regular, monospace; margin-left: 6px;" id="networkStatsText">26 Nodes · 73 Edges</span>
      </div>

      <!-- 3D Three.js WebGL Canvas -->
      <canvas id="threeCanvas"></canvas>

      <!-- Floating 3D HUD Controls -->
      <div id="threeHud" class="three-hud">
        <button class="hud-btn active" id="btnFloat" onclick="toggle3DFloating()" title="Toggle organic zero-gravity floating drift (F)">
          <span id="floatIcon">🌊</span> Float
        </button>
        <button class="hud-btn active" id="btnAutoRotate" onclick="toggle3DAutoRotate()" title="Toggle orbital auto-spin (Space)">
          <span id="autoRotateIcon">🔄</span> Spin
        </button>
        <button class="hud-btn" onclick="reset3DCamera()" title="Focus on central researcher">
          <span>🔭</span> Focus
        </button>
        <button class="hud-btn" onclick="set3DCameraPreset('iso')" title="Isometric 3D perspective">
          <span>📐</span> Iso
        </button>
        <button class="hud-btn" onclick="set3DCameraPreset('top')" title="Top-down orbital view">
          <span>⬇️</span> Top
        </button>
      </div>

      <!-- Interactive 2D SVG Canvas with Spatial Grid Pattern -->
      <svg id="networkSvg" width="100%" height="100%">
        <defs>
          <pattern id="gridPattern" width="40" height="40" patternUnits="userSpaceOnUse">
            <circle cx="20" cy="20" r="1.2" fill="var(--grid-dot)" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" fill="url(#gridPattern)" pointer-events="none" />
        <g id="viewport">
          <g id="linksLayer"></g>
          <g id="nodesLayer"></g>
        </g>
      </svg>

      <!-- Legend -->
      <div class="graph-legend">
        <div class="legend-row">
          <div class="legend-dot" style="background:var(--color-primary); border: 2px solid var(--color-primary-hover);"></div>
          <span>Focus Researcher</span>
        </div>
        <div class="legend-row">
          <div class="legend-dot" style="background:var(--color-teal); border: 2px solid #047857;"></div>
          <span>Direct Co-Author (Observed)</span>
        </div>
        <div class="legend-row">
          <div class="legend-dot" style="background:var(--color-orange); border: 2px solid var(--color-orange-border);"></div>
          <span>Prospective Partner (Recommendation)</span>
        </div>
        <div class="legend-row">
          <div class="legend-line" style="background:var(--edge-coauthor);"></div>
          <span>Co-Authorship Edge (Weight)</span>
        </div>
        <div class="legend-row">
          <div class="legend-line" style="border-top: 2px dashed var(--edge-rec); background:none;"></div>
          <span>Predicted Collaboration Link</span>
        </div>
      </div>

      <div id="svgTooltip"></div>
    </div>

    <!-- Right Sidebar Area -->
    <div class="sidebar-pane">
      <div class="sidebar-tabs">
        <button class="tab-item active" onclick="switchSidebarTab('dossier', this)">Researcher Dossier</button>
        <button class="tab-item" onclick="switchSidebarTab('recommendations', this)">Prospective Partners</button>
        <button class="tab-item" onclick="switchSidebarTab('figures', this)">Visual Figures &amp; Charts</button>
        <button class="tab-item" onclick="switchSidebarTab('communities', this)">Disciplinary Clusters</button>
      </div>

      <!-- Tab 1: Researcher Dossier -->
      <div id="tab-dossier" class="sidebar-content">
        <div class="dossier-header">
          <div class="dossier-name" id="dossierName">Luke Zettlemoyer</div>
          <div class="dossier-affiliation" id="dossierAffil">Stanford University, Allen Institute for AI, Meta</div>
        </div>

        <div class="dossier-metrics">
          <div class="metric-card">
            <div class="metric-value" id="metricWorks">40</div>
            <div class="metric-label">Corpus Works</div>
          </div>
          <div class="metric-card">
            <div class="metric-value" id="metricCollabs">260</div>
            <div class="metric-label">Collaborators</div>
          </div>
          <div class="metric-card">
            <div class="metric-value" id="metricCitations">96,575</div>
            <div class="metric-label">Citations</div>
          </div>
          <div class="metric-card">
            <div class="metric-value" id="metricOrcid" style="font-size:12px; color:var(--color-teal); font-weight:700;">Verified</div>
            <div class="metric-label">ORCID Verified</div>
          </div>
        </div>

        <div class="section-title">Core Research Topics</div>
        <div class="topic-tags" id="dossierTopics"></div>

        <div class="section-title">Direct Co-Authors (Collaboration Intensity)</div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>Co-Author</th>
                <th>Newman Weight</th>
                <th>Joint Works</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody id="coauthorsTableBody"></tbody>
          </table>
        </div>

        <div class="section-title">Recent Publications in Corpus</div>
        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>Year</th>
                <th>Citations</th>
                <th>Title &amp; Venue</th>
              </tr>
            </thead>
            <tbody id="papersTableBody"></tbody>
          </table>
        </div>
      </div>

      <!-- Tab 2: Prospective Recommendations -->
      <div id="tab-recommendations" class="sidebar-content" style="display: none;">
        <div style="font-size: 13px; color: var(--color-muted); margin-bottom: 12px; line-height: 1.4;">
          Hybrid topological &amp; semantic recommendation model (40% Adamic-Adar + 60% Topic Cosine Alignment).
        </div>
        <div id="recommendationsList"></div>
      </div>

      <!-- Tab 3: Visual Figures & Charts -->
      <div id="tab-figures" class="sidebar-content" style="display: none;">
        <div style="font-size: 13px; color: var(--color-muted); margin-bottom: 14px;">
          Publication-ready empirical evaluation charts generated from the OpenAlex AI/ML corpus. Click any figure to enlarge.
        </div>
        <div class="figures-grid" id="figuresGrid"></div>
      </div>

      <!-- Tab 4: Disciplinary Clusters -->
      <div id="tab-communities" class="sidebar-content" style="display: none;">
        <div style="font-size: 13px; color: var(--color-muted); margin-bottom: 14px;">
          Louvain modularity partition across 22,037 connected researchers (Q = 0.742, 60 distinct subfields).
        </div>
        <div id="communitiesList"></div>
      </div>
    </div>
  </div>

  <!-- Figure Lightbox Modal -->
  <div id="figModal" onclick="closeFigureModal(event)">
    <div class="modal-box" onclick="event.stopPropagation()">
      <button class="modal-close" onclick="closeFigureModal()">&times;</button>
      <div id="modalFigTitle" style="font-size: 16px; font-weight: 700; color: var(--color-navy); margin-bottom: 6px;">Figure Title</div>
      <div id="modalFigDesc" style="font-size: 12px; color: var(--color-muted); margin-bottom: 12px; line-height: 1.4;">Figure Description</div>
      <img id="modalFigImg" src="" alt="Enlarged Publication Figure" style="width: 100%; height: auto; border-radius: 6px; border: 1px solid var(--border-subtle); display: block;">
    </div>
  </div>

  <script>
    // -------------------------------------------------------------------------
    // Pre-Baked Fallback Data (Zero Latency Instant Initial Render)
    // -------------------------------------------------------------------------
    const DEFAULT_DATA = {"profile": {"author_id": "A5067919401", "name": "Luke Zettlemoyer", "orcid": "https://orcid.org/0009-0008-8296-0764", "paper_count": 40, "institutions": ["Stanford University", "Johns Hopkins University", "Meta (Israel)", "Allen Institute for Artificial Intelligence", "University of Hong Kong", "University of Massachusetts Amherst", "University of Washington", "New York University", "Meta (United States)", "University of California, Los Angeles", "Carnegie Mellon University"], "topics": [{"topic_id": "T10028", "name": "Topic Modeling", "count": 39}, {"topic_id": "T10181", "name": "Natural Language Processing Techniques", "count": 36}, {"topic_id": "T11714", "name": "Multimodal Machine Learning Applications", "count": 11}, {"topic_id": "T11307", "name": "Domain Adaptation and Few-Shot Learning", "count": 11}, {"topic_id": "T10286", "name": "Information Retrieval and Search Behavior", "count": 4}, {"topic_id": "T10664", "name": "Sentiment Analysis and Opinion Mining", "count": 4}], "collaborator_count": 260, "collaborators": [{"author_id": "A5004412943", "name": "Mike Lewis", "institution": "New York University", "weight": 1.554, "papers_count": 7}, {"author_id": "A5081862885", "name": "Kenton Lee", "institution": "Google (United States)", "weight": 1.333, "papers_count": 4}, {"author_id": "A5039158419", "name": "Sewon Min", "institution": "Meta (United States)", "weight": 1.268, "papers_count": 6}, {"author_id": "A5025887224", "name": "Luheng He", "institution": "Google (United States)", "weight": 1.167, "papers_count": 3}, {"author_id": "A5082305994", "name": "Hannaneh Hajishirzi", "institution": "Johns Hopkins University", "weight": 1.122, "papers_count": 7}, {"author_id": "A5024311574", "name": "Omer Levy", "institution": "Stanford University", "weight": 1.086, "papers_count": 5}, {"author_id": "A5062471396", "name": "Armen Aghajanyan", "institution": "Meta (United States)", "weight": 0.833, "papers_count": 2}, {"author_id": "A5019081674", "name": "Yinhan Liu", "institution": "Meta (United States)", "weight": 0.819, "papers_count": 4}, {"author_id": "A5035142405", "name": "Eunsol Choi", "institution": "Stanford University", "weight": 0.81, "papers_count": 3}, {"author_id": "A5088517824", "name": "Noah A. Smith", "institution": "Stanford University", "weight": 0.791, "papers_count": 5}, {"author_id": "A5066873932", "name": "Wen-tau Yih", "institution": "Meta (Israel)", "weight": 0.769, "papers_count": 4}, {"author_id": "A5082767919", "name": "Mohit Iyyer", "institution": "Stanford University", "weight": 0.768, "papers_count": 4}, {"author_id": "A5063151917", "name": "Ari Holtzman", "institution": "Stanford University", "weight": 0.754, "papers_count": 4}, {"author_id": "A5101509445", "name": "Matthew E. Peters", "institution": "University of Washington", "weight": 0.654, "papers_count": 4}, {"author_id": "A5011974509", "name": "Marjan Ghazvininejad", "institution": "Meta (United States)", "weight": 0.619, "papers_count": 3}, {"author_id": "A5075834790", "name": "Naman Goyal", "institution": "Meta (United States)", "weight": 0.558, "papers_count": 5}, {"author_id": "A5085011940", "name": "Daniel S. Weld", "institution": "Allen Institute", "weight": 0.533, "papers_count": 2}, {"author_id": "A5082136238", "name": "Gabriel Stanovsky", "institution": "Hebrew University of Jerusalem", "weight": 0.5, "papers_count": 1}, {"author_id": "A5045050802", "name": "Sonal Gupta", "institution": "Meta (United States)", "weight": 0.5, "papers_count": 1}, {"author_id": "A5103238719", "name": "Weijia Shi", "institution": "University of Washington", "weight": 0.486, "papers_count": 3}, {"author_id": "A5087565126", "name": "Minjoon Seo", "institution": "LG AI Research (South Korea)", "weight": 0.476, "papers_count": 2}, {"author_id": "A5025255782", "name": "Percy Liang", "institution": "University of North Carolina at Chapel Hill", "weight": 0.397, "papers_count": 3}, {"author_id": "A5051064208", "name": "Danqi Chen", "institution": "Stanford University", "weight": 0.343, "papers_count": 2}, {"author_id": "A_anon_79c9881763", "name": "Mandar Joshi", "institution": "University of Washington", "weight": 0.333, "papers_count": 1}, {"author_id": "A5002499277", "name": "John Wieting", "institution": "Google (United States)", "weight": 0.333, "papers_count": 1}], "papers": [{"paper_id": "W4416036482", "title": "s1: Simple test-time scaling", "year": 2025, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 1973}, {"paper_id": "W4400572793", "title": "MUSE: Machine Unlearning Six-Way Evaluation for Language Models", "year": 2025, "venue": "International Conference on Learning Representations", "citations": 259}, {"paper_id": "W4401042773", "title": "REPLUG: Retrieval-Augmented Black-Box Language Models", "year": 2024, "venue": "Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL-HLT)", "citations": 1210}, {"paper_id": "W4402671236", "title": "OLMo: Accelerating the Science of Language Models", "year": 2024, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 921}, {"paper_id": "W4402671286", "title": "Dolma: an Open Corpus of Three Trillion Tokens for Language Model Pretraining Research", "year": 2024, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 685}, {"paper_id": "W4415798713", "title": "DataComp-LM: In search of the next generation of training sets for language models", "year": 2024, "venue": "neural information processing systems", "citations": 635}, {"paper_id": "W4401042371", "title": "Trusting Your Evidence: Hallucinate Less with Context-aware Decoding", "year": 2024, "venue": "Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL-HLT)", "citations": 550}, {"paper_id": "W4387985331", "title": "Detecting Pretraining Data from Large Language Models", "year": 2024, "venue": "International Conference on Learning Representations", "citations": 513}, {"paper_id": "W4402667037", "title": "The Belebele Benchmark: a Parallel Reading Comprehension Dataset in 122 Language Variants", "year": 2024, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 486}, {"paper_id": "W7133214447", "title": "Toolformer: Language Models Can Teach Themselves to Use Tools", "year": 2023, "venue": "neural information processing systems", "citations": 7861}, {"paper_id": "W7133233472", "title": "QLoRA: Efficient Finetuning of Quantized LLMs", "year": 2023, "venue": "neural information processing systems", "citations": 7544}, {"paper_id": "W4389519598", "title": "FActScore: Fine-grained Atomic Evaluation of Factual Precision in Long Form Text Generation", "year": 2023, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 2384}, {"paper_id": "W7133189643", "title": "LIMA: Less Is More for Alignment", "year": 2023, "venue": "neural information processing systems", "citations": 2049}, {"paper_id": "W4385571645", "title": "Contrastive Decoding: Open-ended Text Generation as Optimization", "year": 2023, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 879}, {"paper_id": "W4385571045", "title": "Towards Understanding Chain-of-Thought Prompting: An Empirical Study of What Matters", "year": 2023, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 489}, {"paper_id": "W4385570594", "title": "One Embedder, Any Task: Instruction-Finetuned Text Embeddings", "year": 2023, "venue": "Findings of the Association for Computational Linguistics: ACL (Findings of ACL)", "citations": 412}, {"paper_id": "W4385567149", "title": "Rethinking the Role of Demonstrations: What Makes In-Context Learning Work?", "year": 2022, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 2440}, {"paper_id": "W4385565879", "title": "Few-shot Learning with Multilingual Generative Language Models", "year": 2022, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 531}, {"paper_id": "W7133262701", "title": "Memorization Without Overfitting: Analyzing the Training Dynamics of Large Language Models", "year": 2022, "venue": "neural information processing systems", "citations": 513}, {"paper_id": "W3210277894", "title": "MetaICL: Learning to Learn In Context", "year": 2022, "venue": "Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL-HLT)", "citations": 482}, {"paper_id": "W4385572953", "title": "UnifiedSKG: Unifying and Multi-Tasking Structured Knowledge Grounding with Text-to-Text Language Models", "year": 2022, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 449}, {"paper_id": "W3118216348", "title": "Intrinsic Dimensionality Explains the Effectiveness of Language Model Fine-Tuning", "year": 2021, "venue": "Academic Venue", "citations": 1200}, {"paper_id": "W2982399380", "title": "BART: Denoising Sequence-to-Sequence Pre-training for Natural Language Generation, Translation, and Comprehension", "year": 2020, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 15130}, {"paper_id": "W2983040767", "title": "Unsupervised Cross-lingual Representation Learning at Scale", "year": 2020, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 11144}, {"paper_id": "W3001434439", "title": "Multilingual Denoising Pre-training for Neural Machine Translation", "year": 2020, "venue": "Transactions of the Association for Computational Linguistics", "citations": 2612}, {"paper_id": "W2962753370", "title": "SpanBERT: Improving Pre-training by Representing and Predicting Spans", "year": 2020, "venue": "Transactions of the Association for Computational Linguistics", "citations": 2555}, {"paper_id": "W3104748221", "title": "Scalable Zero-shot Entity Linking with Dense Entity Retrieval", "year": 2020, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 793}, {"paper_id": "W3100292568", "title": "AmbigQA: Answering Ambiguous Open-domain Questions", "year": 2020, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 617}, {"paper_id": "W2937808806", "title": "Mask-Predict: Parallel Decoding of Conditional Masked Language Models", "year": 2019, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 875}, {"paper_id": "W2947599143", "title": "Evaluating Gender Bias in Machine Translation", "year": 2019, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 649}, {"paper_id": "W2787560479", "title": "Deep Contextualized Word Representations", "year": 2018, "venue": "Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL-HLT)", "citations": 15639}, {"paper_id": "W2793978524", "title": "AllenNLP: A Deep Semantic Natural Language Processing Platform", "year": 2018, "venue": "Workshop for NLP Open Source Software (NLP-OSS)", "citations": 1500}, {"paper_id": "W2888302696", "title": "QuAC: Question Answering in Context", "year": 2018, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 965}, {"paper_id": "W2798139452", "title": "Adversarial Example Generation with Syntactically Controlled Paraphrase Networks", "year": 2018, "venue": "Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL-HLT)", "citations": 883}, {"paper_id": "W2797051334", "title": "Higher-Order Coreference Resolution with Coarse-to-Fine Inference", "year": 2018, "venue": "Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL-HLT)", "citations": 570}, {"paper_id": "W2888329843", "title": "Dissecting Contextual Word Embeddings: Architecture and Representation", "year": 2018, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 561}, {"paper_id": "W2612431505", "title": "TriviaQA: A Large Scale Distantly Supervised Challenge Dataset for Reading Comprehension", "year": 2017, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 4965}, {"paper_id": "W2738152205", "title": "End-to-end Neural Coreference Resolution", "year": 2017, "venue": "Conference on Empirical Methods in Natural Language Processing (EMNLP)", "citations": 1184}, {"paper_id": "W2624677889", "title": "Zero-Shot Relation Extraction via Reading Comprehension", "year": 2017, "venue": "Conference on Computational Natural Language Learning", "citations": 925}, {"paper_id": "W2740765036", "title": "Deep Semantic Role Labeling: What Works and What\u2019s Next", "year": 2017, "venue": "Proceedings of the conference - Association for Computational Linguistics. Meeting", "citations": 543}]}, "graph": {"query_author_id": "A5067919401", "nodes": [{"id": "A5067919401", "label": "Luke Zettlemoyer", "group": "query", "institution": "Stanford University", "paper_count": 40, "val": 24, "x": 0.0, "y": 0.0, "fixed": true}, {"id": "A5004412943", "label": "Mike Lewis", "group": "coauthor", "institution": "New York University", "weight": 1.554, "papers_count": 7, "val": 12, "x": 54.42, "y": -24.06, "fixed": false}, {"id": "A5081862885", "label": "Kenton Lee", "group": "coauthor", "institution": "Google (United States)", "weight": 1.333, "papers_count": 4, "val": 11, "x": 100.38, "y": 21.01, "fixed": false}, {"id": "A5039158419", "label": "Sewon Min", "group": "coauthor", "institution": "Meta (United States)", "weight": 1.268, "papers_count": 6, "val": 11, "x": 37.64, "y": 78.29, "fixed": false}, {"id": "A5025887224", "label": "Luheng He", "group": "coauthor", "institution": "Google (United States)", "weight": 1.167, "papers_count": 3, "val": 11, "x": 90.49, "y": 121.93, "fixed": false}, {"id": "A5082305994", "label": "Hannaneh Hajishirzi", "group": "coauthor", "institution": "Johns Hopkins University", "weight": 1.122, "papers_count": 7, "val": 11, "x": -50.91, "y": 97.75, "fixed": false}, {"id": "A5024311574", "label": "Omer Levy", "group": "coauthor", "institution": "Stanford University", "weight": 1.086, "papers_count": 5, "val": 11, "x": -4.32, "y": 71.55, "fixed": false}, {"id": "A5062471396", "label": "Armen Aghajanyan", "group": "coauthor", "institution": "Meta (United States)", "weight": 0.833, "papers_count": 2, "val": 10, "x": -0.59, "y": 126.43, "fixed": false}, {"id": "A5019081674", "label": "Yinhan Liu", "group": "coauthor", "institution": "Meta (United States)", "weight": 0.819, "papers_count": 4, "val": 10, "x": -91.7, "y": 17.84, "fixed": false}, {"id": "A5035142405", "label": "Eunsol Choi", "group": "coauthor", "institution": "Stanford University", "weight": 0.81, "papers_count": 3, "val": 10, "x": -122.17, "y": 73.85, "fixed": false}, {"id": "A5088517824", "label": "Noah A. Smith", "group": "coauthor", "institution": "Stanford University", "weight": 0.791, "papers_count": 5, "val": 10, "x": -112.37, "y": 38.67, "fixed": false}, {"id": "A5066873932", "label": "Wen-tau Yih", "group": "coauthor", "institution": "Meta (Israel)", "weight": 0.769, "papers_count": 4, "val": 10, "x": -46.69, "y": 9.54, "fixed": false}, {"id": "A5082767919", "label": "Mohit Iyyer", "group": "coauthor", "institution": "Stanford University", "weight": 0.768, "papers_count": 4, "val": 10, "x": -96.82, "y": -9.84, "fixed": false}, {"id": "A5063151917", "label": "Ari Holtzman", "group": "coauthor", "institution": "Stanford University", "weight": 0.754, "papers_count": 4, "val": 10, "x": -109.49, "y": -43.67, "fixed": false}, {"id": "A5101509445", "label": "Matthew E. Peters", "group": "coauthor", "institution": "University of Washington", "weight": 0.654, "papers_count": 4, "val": 10, "x": -61.49, "y": -77.81, "fixed": false}, {"id": "A5011974509", "label": "Marjan Ghazvininejad", "group": "coauthor", "institution": "Meta (United States)", "weight": 0.619, "papers_count": 3, "val": 10, "x": -71.75, "y": -103.5, "fixed": false}, {"id": "A5075834790", "label": "Naman Goyal", "group": "coauthor", "institution": "Meta (United States)", "weight": 0.558, "papers_count": 5, "val": 10, "x": -1.98, "y": -106.99, "fixed": false}, {"id": "A5085011940", "label": "Daniel S. Weld", "group": "coauthor", "institution": "Allen Institute", "weight": 0.533, "papers_count": 2, "val": 10, "x": -4.48, "y": -74.9, "fixed": false}, {"id": "A5082136238", "label": "Gabriel Stanovsky", "group": "coauthor", "institution": "Hebrew University of Jerusalem", "weight": 0.5, "papers_count": 1, "val": 10, "x": 51.54, "y": -113.37, "fixed": false}, {"id": "A5045050802", "label": "Sonal Gupta", "group": "coauthor", "institution": "Meta (United States)", "weight": 0.5, "papers_count": 1, "val": 10, "x": 108.12, "y": -46.61, "fixed": false}, {"id": "A5103238719", "label": "Weijia Shi", "group": "coauthor", "institution": "University of Washington", "weight": 0.486, "papers_count": 3, "val": 10, "x": 136.2, "y": -29.03, "fixed": false}, {"id": "A5016956470", "label": "Douwe Kiela", "group": "recommended", "institution": "University of North Carolina at Chapel Hill", "hybrid_score": 0.9441, "topic_similarity": 0.9068, "adamic_adar_score": 5.8095, "rationale": "Shares 24 mutual co-author(s) and strong alignment in Domain Adaptation and Few-Shot Learning.", "val": 16, "x": 275.3, "y": 100.44, "fixed": false}, {"id": "A5037862554", "label": "David Wadden", "group": "recommended", "institution": "University of Washington", "hybrid_score": 0.9345, "topic_similarity": 0.9647, "adamic_adar_score": 5.166, "rationale": "Shares 22 mutual co-author(s) and strong alignment in Domain Adaptation and Few-Shot Learning.", "val": 16, "x": -10.62, "y": 299.22, "fixed": false}, {"id": "A5003423990", "label": "Alexander Wettig", "group": "recommended", "institution": "Princeton University", "hybrid_score": 0.8693, "topic_similarity": 0.9218, "adamic_adar_score": 4.593, "rationale": "Shares 19 mutual co-author(s) and strong alignment in Topic Modeling.", "val": 16, "x": -282.24, "y": 80.5, "fixed": false}, {"id": "A5104036615", "label": "Amanpreet Singh", "group": "recommended", "institution": "New York University", "hybrid_score": 0.7875, "topic_similarity": 0.8603, "adamic_adar_score": 3.941, "rationale": "Shares 17 mutual co-author(s) and strong alignment in Topic Modeling.", "val": 16, "x": -167.17, "y": -248.41, "fixed": false}, {"id": "A5080628250", "label": "Binyuan Hui", "group": "recommended", "institution": "Independent / Unaffiliated", "hybrid_score": 0.7807, "topic_similarity": 0.8489, "adamic_adar_score": 3.941, "rationale": "Shares 17 mutual co-author(s) and strong alignment in Topic Modeling.", "val": 16, "x": 180.82, "y": -230.95, "fixed": false}], "links": [{"source": "A5067919401", "target": "A5004412943", "weight": 1.554, "papers_count": 7, "type": "coauthor"}, {"source": "A5067919401", "target": "A5081862885", "weight": 1.333, "papers_count": 4, "type": "coauthor"}, {"source": "A5067919401", "target": "A5039158419", "weight": 1.268, "papers_count": 6, "type": "coauthor"}, {"source": "A5067919401", "target": "A5025887224", "weight": 1.167, "papers_count": 3, "type": "coauthor"}, {"source": "A5067919401", "target": "A5082305994", "weight": 1.122, "papers_count": 7, "type": "coauthor"}, {"source": "A5067919401", "target": "A5024311574", "weight": 1.086, "papers_count": 5, "type": "coauthor"}, {"source": "A5067919401", "target": "A5062471396", "weight": 0.833, "papers_count": 2, "type": "coauthor"}, {"source": "A5067919401", "target": "A5019081674", "weight": 0.819, "papers_count": 4, "type": "coauthor"}, {"source": "A5067919401", "target": "A5035142405", "weight": 0.81, "papers_count": 3, "type": "coauthor"}, {"source": "A5067919401", "target": "A5088517824", "weight": 0.791, "papers_count": 5, "type": "coauthor"}, {"source": "A5067919401", "target": "A5066873932", "weight": 0.769, "papers_count": 4, "type": "coauthor"}, {"source": "A5067919401", "target": "A5082767919", "weight": 0.768, "papers_count": 4, "type": "coauthor"}, {"source": "A5067919401", "target": "A5063151917", "weight": 0.754, "papers_count": 4, "type": "coauthor"}, {"source": "A5067919401", "target": "A5101509445", "weight": 0.654, "papers_count": 4, "type": "coauthor"}, {"source": "A5067919401", "target": "A5011974509", "weight": 0.619, "papers_count": 3, "type": "coauthor"}, {"source": "A5067919401", "target": "A5075834790", "weight": 0.558, "papers_count": 5, "type": "coauthor"}, {"source": "A5067919401", "target": "A5085011940", "weight": 0.533, "papers_count": 2, "type": "coauthor"}, {"source": "A5067919401", "target": "A5082136238", "weight": 0.5, "papers_count": 1, "type": "coauthor"}, {"source": "A5067919401", "target": "A5045050802", "weight": 0.5, "papers_count": 1, "type": "coauthor"}, {"source": "A5067919401", "target": "A5103238719", "weight": 0.486, "papers_count": 3, "type": "coauthor"}, {"source": "A5081862885", "target": "A5101509445", "weight": 0.167, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5081862885", "target": "A5082767919", "weight": 0.167, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5019081674", "target": "A5085011940", "weight": 0.2, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5019081674", "target": "A5075834790", "weight": 0.386, "papers_count": 3, "type": "inter_coauthor"}, {"source": "A5019081674", "target": "A5024311574", "weight": 0.676, "papers_count": 3, "type": "inter_coauthor"}, {"source": "A5063151917", "target": "A5088517824", "weight": 0.111, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5063151917", "target": "A5082305994", "weight": 0.167, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5081862885", "weight": 0.667, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5019081674", "weight": 0.286, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5075834790", "weight": 0.377, "papers_count": 3, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5066873932", "weight": 0.216, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5039158419", "weight": 0.601, "papers_count": 3, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5011974509", "weight": 0.286, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5103238719", "weight": 0.143, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5082305994", "weight": 0.458, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5025887224", "weight": 0.667, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5082767919", "weight": 0.125, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5004412943", "target": "A5024311574", "weight": 0.143, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5066873932", "target": "A5075834790", "weight": 0.091, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5066873932", "target": "A5101509445", "weight": 0.333, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5066873932", "target": "A5088517824", "weight": 0.111, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5066873932", "target": "A5103238719", "weight": 0.2, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5066873932", "target": "A5082305994", "weight": 0.125, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5066873932", "target": "A5082767919", "weight": 0.125, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5039158419", "target": "A5063151917", "weight": 0.167, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5039158419", "target": "A5066873932", "weight": 0.268, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5039158419", "target": "A5088517824", "weight": 0.243, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5039158419", "target": "A5103238719", "weight": 0.143, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5039158419", "target": "A5082305994", "weight": 1.168, "papers_count": 6, "type": "inter_coauthor"}, {"source": "A5039158419", "target": "A5082767919", "weight": 0.125, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5011974509", "target": "A5019081674", "weight": 0.619, "papers_count": 3, "type": "inter_coauthor"}, {"source": "A5011974509", "target": "A5075834790", "weight": 0.286, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5011974509", "target": "A5024311574", "weight": 0.476, "papers_count": 2, "type": "inter_coauthor"}, {"source": "A5045050802", "target": "A5062471396", "weight": 0.5, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5088517824", "target": "A5101509445", "weight": 0.917, "papers_count": 3, "type": "inter_coauthor"}, {"source": "A5082136238", "target": "A5088517824", "weight": 0.5, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5082305994", "target": "A5101509445", "weight": 0.029, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5082305994", "target": "A5088517824", "weight": 0.441, "papers_count": 5, "type": "inter_coauthor"}, {"source": "A5082305994", "target": "A5082767919", "weight": 0.125, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5025887224", "target": "A5081862885", "weight": 1.167, "papers_count": 3, "type": "inter_coauthor"}, {"source": "A5025887224", "target": "A5082305994", "weight": 0.333, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5082767919", "target": "A5101509445", "weight": 0.167, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5024311574", "target": "A5085011940", "weight": 0.2, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5024311574", "target": "A5075834790", "weight": 0.143, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5024311574", "target": "A5088517824", "weight": 0.2, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5024311574", "target": "A5035142405", "weight": 0.333, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5035142405", "target": "A5085011940", "weight": 0.333, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5035142405", "target": "A5082767919", "weight": 0.143, "papers_count": 1, "type": "inter_coauthor"}, {"source": "A5067919401", "target": "A5016956470", "score": 0.9441, "type": "recommended"}, {"source": "A5067919401", "target": "A5037862554", "score": 0.9345, "type": "recommended"}, {"source": "A5067919401", "target": "A5003423990", "score": 0.8693, "type": "recommended"}, {"source": "A5067919401", "target": "A5104036615", "score": 0.7875, "type": "recommended"}, {"source": "A5067919401", "target": "A5080628250", "score": 0.7807, "type": "recommended"}]}, "recs": {"query_author_id": "A5067919401", "query_author_name": "Luke Zettlemoyer", "recommendations": [{"author_id": "A5016956470", "name": "Douwe Kiela", "institution": "University of North Carolina at Chapel Hill", "hybrid_score": 0.9441, "topic_similarity": 0.9068, "adamic_adar_score": 5.8095, "common_collaborators_count": 24, "common_collaborators": ["Dustin Schwenk", "Naman Goyal", "Niklas Muennighoff"], "shared_topics": ["Domain Adaptation and Few-Shot Learning", "Speech and dialogue systems", "Adversarial Robustness in Machine Learning"], "recommendation_rationale": "Shares 24 mutual co-author(s) and strong alignment in Domain Adaptation and Few-Shot Learning."}, {"author_id": "A5037862554", "name": "David Wadden", "institution": "University of Washington", "hybrid_score": 0.9345, "topic_similarity": 0.9647, "adamic_adar_score": 5.166, "common_collaborators_count": 22, "common_collaborators": ["Tushar Khot", "Dustin Schwenk", "Niklas Muennighoff"], "shared_topics": ["Domain Adaptation and Few-Shot Learning", "Multimodal Machine Learning Applications", "Topic Modeling"], "recommendation_rationale": "Shares 22 mutual co-author(s) and strong alignment in Domain Adaptation and Few-Shot Learning."}, {"author_id": "A5003423990", "name": "Alexander Wettig", "institution": "Princeton University", "hybrid_score": 0.8693, "topic_similarity": 0.9218, "adamic_adar_score": 4.593, "common_collaborators_count": 19, "common_collaborators": ["Dustin Schwenk", "Niklas Muennighoff", "Sewon Min"], "shared_topics": ["Topic Modeling", "Multimodal Machine Learning Applications", "Natural Language Processing Techniques"], "recommendation_rationale": "Shares 19 mutual co-author(s) and strong alignment in Topic Modeling."}, {"author_id": "A5104036615", "name": "Amanpreet Singh", "institution": "New York University", "hybrid_score": 0.7875, "topic_similarity": 0.8603, "adamic_adar_score": 3.941, "common_collaborators_count": 17, "common_collaborators": ["Tim Dettmers", "Dustin Schwenk", "Luca Soldaini"], "shared_topics": ["Topic Modeling", "Syntax, Semantics, Linguistic Variation", "Natural Language Processing Techniques"], "recommendation_rationale": "Shares 17 mutual co-author(s) and strong alignment in Topic Modeling."}, {"author_id": "A5080628250", "name": "Binyuan Hui", "institution": "Independent / Unaffiliated", "hybrid_score": 0.7807, "topic_similarity": 0.8489, "adamic_adar_score": 3.941, "common_collaborators_count": 17, "common_collaborators": ["Tim Dettmers", "Dustin Schwenk", "Luca Soldaini"], "shared_topics": ["Topic Modeling", "Natural Language Processing Techniques"], "recommendation_rationale": "Shares 17 mutual co-author(s) and strong alignment in Topic Modeling."}]}, "comms": {"count": 10, "communities": [{"community_id": 1, "author_count": 1382, "internal_edges": 12500, "leading_researchers": ["Luke Zettlemoyer (str=37.5)", "Noah A. Smith (str=23.2)", "Hannaneh Hajishirzi (str=22.4)"], "core_topics": ["Topic Modeling", "Natural Language Processing Techniques", "Domain Adaptation and Few-Shot Learning", "Multimodal Machine Learning Applications"], "key_venues": ["Proceedings of the conference - Association for Computational Linguistics. Meeting", "Conference on Empirical Methods in Natural Language Processing (EMNLP)"]}, {"community_id": 2, "author_count": 702, "internal_edges": 30483, "leading_researchers": ["Ryan Babbush (str=18.5)", "Jarrod R. McClean (str=15.7)", "Hartmut Neven (str=14.6)"], "core_topics": ["Quantum Computing Algorithms and Architecture", "Quantum many-body systems", "Quantum Information and Cryptography", "Advanced Chemical Physics Studies"], "key_venues": ["Nature", "Science"]}, {"community_id": 3, "author_count": 594, "internal_edges": 4258, "leading_researchers": ["Zhiyuan Liu (str=26.3)", "Maosong Sun (str=23.6)", "Jie Tang (str=10.4)"], "core_topics": ["Topic Modeling", "Natural Language Processing Techniques", "Multimodal Machine Learning Applications", "Domain Adaptation and Few-Shot Learning"], "key_venues": ["Proceedings of the conference - Association for Computational Linguistics. Meeting", "neural information processing systems"]}, {"community_id": 4, "author_count": 591, "internal_edges": 7461, "leading_researchers": ["Furu Wei (str=13.6)", "Jianfeng Gao (str=13.0)", "Weizhu Chen (str=9.7)"], "core_topics": ["Topic Modeling", "Natural Language Processing Techniques", "Domain Adaptation and Few-Shot Learning", "Multimodal Machine Learning Applications"], "key_venues": ["Proceedings of the conference - Association for Computational Linguistics. Meeting", "Nature"]}, {"community_id": 5, "author_count": 544, "internal_edges": 2561, "leading_researchers": ["Sergey Levine (str=16.5)", "Pieter Abbeel (str=16.5)", "Trevor Darrell (str=11.0)"], "core_topics": ["Reinforcement Learning in Robotics", "Domain Adaptation and Few-Shot Learning", "Robot Manipulation and Learning", "Advanced Neural Network Applications"], "key_venues": ["IEEE Computer Society Conference on Computer Vision and Pattern Recognition/Proceedings - IEEE Computer Society Conference on Computer Vision and Pattern Recognition/Proceedings", "neural information processing systems"]}, {"community_id": 6, "author_count": 511, "internal_edges": 14021, "leading_researchers": ["Bram van Ginneken (str=8.8)", "Pheng\u2010Ann Heng (str=7.9)", "Hao Chen (str=6.9)"], "core_topics": ["AI in cancer detection", "Radiomics and Machine Learning in Medical Imaging", "Artificial Intelligence in Healthcare and Education", "Cell Image Analysis Techniques"], "key_venues": ["IEEE Transactions on Medical Imaging", "Nature Communications"]}, {"community_id": 7, "author_count": 466, "internal_edges": 5487, "leading_researchers": ["David Silver (str=11.8)", "Demis Hassabis (str=11.4)", "Timothy Lillicrap (str=9.9)"], "core_topics": ["Reinforcement Learning in Robotics", "Artificial Intelligence in Games", "Topic Modeling", "Artificial Intelligence Applications"], "key_venues": ["Nature", "Science"]}, {"community_id": 8, "author_count": 415, "internal_edges": 4870, "leading_researchers": ["Kai-Wei Chang (str=6.8)", "William Yang Wang (str=6.0)", "Stella Biderman (str=4.2)"], "core_topics": ["Natural Language Processing Techniques", "Topic Modeling", "Speech Recognition and Synthesis", "Multimodal Machine Learning Applications"], "key_venues": ["Proceedings of the conference - Association for Computational Linguistics. Meeting", "Findings of the Association for Computational Linguistics: EMNLP (Findings of EMNLP)"]}, {"community_id": 9, "author_count": 398, "internal_edges": 2145, "leading_researchers": ["Philip S. Yu (str=16.7)", "Shirui Pan (str=10.4)", "Wenwu Zhu (str=9.9)"], "core_topics": ["Topic Modeling", "Advanced Graph Neural Networks", "Natural Language Processing Techniques", "Domain Adaptation and Few-Shot Learning"], "key_venues": ["Proceedings of the AAAI Conference on Artificial Intelligence", "ACM Computing Surveys"]}, {"community_id": 10, "author_count": 390, "internal_edges": 2610, "leading_researchers": ["Quoc Viet Le (str=18.0)", "Nicholas Evans (str=10.9)", "Massimiliano Todisco (str=10.0)"], "core_topics": ["Topic Modeling", "Speech Recognition and Synthesis", "Natural Language Processing Techniques", "Speech and Audio Processing"], "key_venues": ["neural information processing systems", "IEEE International Conference on Acoustics Speech and Signal Processing"]}]}};

    // -------------------------------------------------------------------------
    // DOM Elements & Canvas State
    // -------------------------------------------------------------------------
    const graphContainer = document.getElementById('graphContainer');
    const threeCanvas = document.getElementById('threeCanvas');
    const threeHud = document.getElementById('threeHud');
    const svg = document.getElementById('networkSvg');
    const viewport = document.getElementById('viewport');
    const linksLayer = document.getElementById('linksLayer');
    const nodesLayer = document.getElementById('nodesLayer');
    const tooltip = document.getElementById('svgTooltip');

    let graphMode = '3d'; // '3d' or '2d'
    let graphData = { nodes: [], links: [] };
    let currentAuthorId = 'A5067919401'; // Default: Luke Zettlemoyer
    let showRecommendations = true;

    // 2D Viewport transform state
    let view = { x: 0, y: 0, scale: 1.0 };
    let isPanning = false;
    let panStart = { x: 0, y: 0 };
    let draggedNode = null;
    let hoveredNodeId = null;
    let animFrameId = null;
    let simulationFrameId = null;

    // Three.js State
    let scene, camera, renderer, controls, raycaster, mouse;
    let threeNodes = [];       // sphere meshes
    let threeLinks = [];       // line meshes
    let threeParticles = [];   // animated pulse points
    let threeSprites = [];     // billboard text labels
    let threeAnimId = null;
    let hoveredThreeMesh = null;
    let threeAutoRotate = true;
    let queryAuraRing = null;

    // -------------------------------------------------------------------------
    // Theme Management: Bright / Dark Mode
    // -------------------------------------------------------------------------
    function setTheme(theme) {
      document.documentElement.setAttribute('data-theme', theme);
      try { localStorage.setItem('scholarlykg_theme', theme); } catch(e){}
      const icon = document.getElementById('themeIcon');
      const label = document.getElementById('themeLabel');
      if (theme === 'dark') {
        if (icon) icon.innerText = '☀️';
        if (label) label.innerText = 'Bright';
      } else {
        if (icon) icon.innerText = '🌙';
        if (label) label.innerText = 'Dark';
      }

      // Update 2D SVG
      if (nodesLayer && graphData && graphData.nodes && graphData.nodes.length > 0) {
        renderSvg();
      }

      // Update 3D Three.js theme colors
      if (renderer && scene) {
        updateThreeTheme(theme === 'dark');
      }
    }

    function toggleTheme() {
      const current = document.documentElement.getAttribute('data-theme') || 'light';
      setTheme(current === 'dark' ? 'light' : 'dark');
    }

    function initTheme() {
      let saved = null;
      try { saved = localStorage.getItem('scholarlykg_theme'); } catch(e){}
      if (!saved && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
        saved = 'dark';
      }
      setTheme(saved || 'light');
    }

    // -------------------------------------------------------------------------
    // View Switcher (3D Universe <-> 2D Canvas)
    // -------------------------------------------------------------------------
    function switchGraphMode(mode) {
      graphMode = mode;
      const btn3D = document.getElementById('btnView3D');
      const btn2D = document.getElementById('btnView2D');

      if (mode === '3d') {
        if (btn3D) btn3D.classList.add('active');
        if (btn2D) btn2D.classList.remove('active');
        threeCanvas.style.display = 'block';
        threeHud.style.display = 'flex';
        svg.style.display = 'none';

        if (!renderer) {
          initThreeScene();
        } else {
          resizeThree();
        }
      } else {
        if (btn2D) btn2D.classList.add('active');
        if (btn3D) btn3D.classList.remove('active');
        threeCanvas.style.display = 'none';
        threeHud.style.display = 'none';
        svg.style.display = 'block';

        renderSvg();
        setTimeout(() => autoFitGraph(false), 50);
      }
    }

    // -------------------------------------------------------------------------
    // 3D Three.js Graph Engine
    // -------------------------------------------------------------------------
    let threeFloating = true;
    let threeClock = null;
    let threeStarfield = null;
    let queryAuraOuter = null;
    let queryAuraInner = null;

    function initThreeScene() {
      if (typeof THREE === 'undefined') {
        console.warn('Three.js not loaded, falling back to 2D canvas');
        switchGraphMode('2d');
        return;
      }

      const width = graphContainer.clientWidth || 800;
      const height = graphContainer.clientHeight || 600;

      // Renderer with high-performance antialiasing
      renderer = new THREE.WebGLRenderer({
        canvas: threeCanvas,
        antialias: true,
        alpha: true,
        powerPreference: 'high-performance'
      });
      renderer.setSize(width, height);
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
      renderer.toneMapping = THREE.ACESFilmicToneMapping;
      renderer.toneMappingExposure = 1.1;

      // Scene & Camera
      scene = new THREE.Scene();
      camera = new THREE.PerspectiveCamera(45, width / height, 1, 3500);
      camera.position.set(0, 160, 520);

      // OrbitControls with cinematic damping
      controls = new THREE.OrbitControls(camera, renderer.domElement);
      controls.enableDamping = true;
      controls.dampingFactor = 0.05;
      controls.autoRotate = threeAutoRotate;
      controls.autoRotateSpeed = 0.65;
      controls.maxDistance = 1500;
      controls.minDistance = 60;
      controls.target.set(0, 0, 0);

      // Raycaster & Mouse Pointer
      raycaster = new THREE.Raycaster();
      mouse = new THREE.Vector2(-999, -999);

      // Clock for organic harmonic wave floating
      threeClock = new THREE.Clock();

      // Lights, Fog, Grid, Starfield
      const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      updateThreeTheme(isDark);

      // Event Listeners for 3D Interaction
      threeCanvas.addEventListener('pointermove', onThreePointerMove);
      threeCanvas.addEventListener('click', onThreeClick);
      threeCanvas.addEventListener('pointerleave', () => {
        mouse.set(-999, -999);
        hideTooltip();
        resetThreeHover();
      });

      // Populate 3D scene from current graphData
      if (graphData && graphData.nodes && graphData.nodes.length > 0) {
        buildThreeGraph(graphData);
      }

      // Start animation loop
      if (!threeAnimId) {
        animateThree();
      }
    }

    function updateThreeTheme(isDark) {
      if (!scene) return;

      // Clear existing lights, grid, starfield
      const toRemove = [];
      scene.children.forEach(c => {
        if (c.isLight || c.isGridHelper || c.isFog || c === threeStarfield) {
          toRemove.push(c);
        }
      });
      toRemove.forEach(c => scene.remove(c));

      // Theme-adaptive Fog
      const fogColor = isDark ? 0x070b14 : 0xf8fafc;
      scene.fog = new THREE.FogExp2(fogColor, isDark ? 0.00065 : 0.00045);

      // Multi-Light Lighting Setup (High-Fidelity Studio & Ambient)
      if (isDark) {
        const ambLight = new THREE.AmbientLight(0x8899bb, 1.1);
        const dirLight = new THREE.DirectionalLight(0x38bdf8, 1.4);
        dirLight.position.set(300, 500, 400);
        const fillLight = new THREE.DirectionalLight(0x818cf8, 0.7);
        fillLight.position.set(-300, -200, -300);
        const pointLight = new THREE.PointLight(0x60a5fa, 2.2, 700);
        pointLight.position.set(0, 0, 0);
        scene.add(ambLight, dirLight, fillLight, pointLight);
      } else {
        const ambLight = new THREE.AmbientLight(0xffffff, 1.4);
        const dirLight = new THREE.DirectionalLight(0x2563eb, 1.1);
        dirLight.position.set(300, 500, 400);
        const fillLight = new THREE.DirectionalLight(0x64748b, 0.6);
        fillLight.position.set(-300, -200, -300);
        const pointLight = new THREE.PointLight(0x3b82f6, 1.4, 700);
        pointLight.position.set(0, 0, 0);
        scene.add(ambLight, dirLight, fillLight, pointLight);
      }

      // Spatial Perspective Grid
      const gridColor1 = isDark ? 0x1e293b : 0xcbd5e1;
      const gridColor2 = isDark ? 0x0f172a : 0xe2e8f0;
      const grid = new THREE.GridHelper(960, 32, gridColor1, gridColor2);
      grid.position.y = -130;
      scene.add(grid);

      // Ambient Deep Cosmic Dust / Starfield Particles
      const starCount = 500;
      const starGeom = new THREE.BufferGeometry();
      const starPositions = new Float32Array(starCount * 3);
      for (let i = 0; i < starCount * 3; i += 3) {
        starPositions[i] = (Math.random() - 0.5) * 1600;
        starPositions[i+1] = (Math.random() - 0.5) * 1200;
        starPositions[i+2] = (Math.random() - 0.5) * 1600;
      }
      starGeom.setAttribute('position', new THREE.BufferAttribute(starPositions, 3));
      const starMat = new THREE.PointsMaterial({
        color: isDark ? 0x60a5fa : 0x94a3b8,
        size: isDark ? 2.4 : 1.8,
        transparent: true,
        opacity: isDark ? 0.40 : 0.25
      });
      threeStarfield = new THREE.Points(starGeom, starMat);
      scene.add(threeStarfield);

      // Re-create text billboard sprites with updated theme colors
      threeNodes.forEach(mesh => {
        if (mesh.userData && mesh.userData.node) {
          const node = mesh.userData.node;
          if (mesh.userData.sprite) {
            scene.remove(mesh.userData.sprite);
          }
          const sprite = createTextSprite(node.label, node.group, isDark);
          sprite.position.set(mesh.position.x, mesh.position.y + mesh.userData.origRadius + 11, mesh.position.z);
          scene.add(sprite);
          mesh.userData.sprite = sprite;
        }
      });
    }

    function buildThreeGraph(data) {
      if (!scene) return;

      // Clean existing nodes, links, particles, sprites, aura rings
      threeNodes.forEach(m => scene.remove(m));
      threeLinks.forEach(m => scene.remove(m));
      threeParticles.forEach(p => scene.remove(p.mesh));
      threeSprites.forEach(s => scene.remove(s));
      if (queryAuraOuter) scene.remove(queryAuraOuter);
      if (queryAuraInner) scene.remove(queryAuraInner);

      threeNodes = [];
      threeLinks = [];
      threeParticles = [];
      threeSprites = [];
      queryAuraOuter = null;
      queryAuraInner = null;

      const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      const nodes = data.nodes || [];
      const links = data.links || [];
      const nodeMap = {};
      const nodeMeshMap = {};

      const coauthors = nodes.filter(n => n.group === 'coauthor');
      const recs = nodes.filter(n => n.group === 'recommended');

      // 1. Calculate Organic 3D Base Positions with Tie-Strength Clustering
      nodes.forEach(node => {
        if (node.group === 'query') {
          node.x3 = 0; node.y3 = 0; node.z3 = 0;
        } else if (node.group === 'coauthor') {
          const idx = coauthors.indexOf(node);
          const total = Math.max(1, coauthors.length);
          const w = node.weight || 1;
          const tieProximity = Math.max(0, Math.min(1, (w - 1) / 3));
          const r = 145 + (1 - tieProximity) * 65 + (idx % 4) * 12;
          const phi = Math.acos(1 - 2 * ((idx + 0.5) / total));
          const theta = Math.PI * (1 + Math.sqrt(5)) * (idx + 0.5);
          node.x3 = r * Math.sin(phi) * Math.cos(theta);
          node.y3 = (r * Math.cos(phi)) * 0.42; // Organic flattened disk elevation
          node.z3 = r * Math.sin(phi) * Math.sin(theta);
        } else {
          const idx = recs.indexOf(node);
          const total = Math.max(1, recs.length);
          const angle = (idx / total) * 2 * Math.PI + 0.42;
          const r = 285 + (idx % 3) * 24;
          node.x3 = r * Math.cos(angle);
          node.y3 = ((idx % 3) - 1) * 30;
          node.z3 = r * Math.sin(angle);
        }
        nodeMap[node.id] = node;
      });

      // 2. Render 3D Node Spheres with Physical Materials & Subtle Glow
      nodes.forEach((node, idx) => {
        if (!showRecommendations && node.group === 'recommended') return;

        let radius = 10;
        let colorHex = 0x059669;
        let emissiveHex = 0x047857;

        if (node.group === 'query') {
          radius = 16;
          colorHex = isDark ? 0x38bdf8 : 0x2563eb;
          emissiveHex = isDark ? 0x0284c7 : 0x1d4ed8;
        } else if (node.group === 'coauthor') {
          radius = 10 + Math.min(6, (node.weight || 1) * 1.5);
          colorHex = isDark ? 0x34d399 : 0x059669;
          emissiveHex = isDark ? 0x059669 : 0x065f46;
        } else {
          radius = 12;
          colorHex = isDark ? 0xfb923c : 0xea580c;
          emissiveHex = isDark ? 0xea580c : 0x9a3412;
        }

        const sphereGeom = new THREE.SphereGeometry(radius, 32, 32);
        const sphereMat = new THREE.MeshStandardMaterial({
          color: colorHex,
          emissive: emissiveHex,
          emissiveIntensity: isDark ? 0.55 : 0.40,
          roughness: 0.20,
          metalness: 0.15
        });

        const mesh = new THREE.Mesh(sphereGeom, sphereMat);
        mesh.position.set(node.x3, node.y3, node.z3);

        // Store harmonic wave floating parameters
        mesh.userData = {
          node: node,
          origRadius: radius,
          origColor: colorHex,
          origEmissive: emissiveHex,
          baseX: node.x3,
          baseY: node.y3,
          baseZ: node.z3,
          freqX: 0.5 + (idx % 5) * 0.12,
          freqY: 0.6 + (idx % 7) * 0.11,
          freqZ: 0.4 + (idx % 6) * 0.13,
          ampX: node.group === 'query' ? 0 : 2.5 + (idx % 3) * 1.2,
          ampY: node.group === 'query' ? 1.8 : 3.5 + (idx % 4) * 1.4,
          ampZ: node.group === 'query' ? 0 : 2.5 + (idx % 3) * 1.2,
          phiX: idx * 1.15,
          phiY: idx * 1.73,
          phiZ: idx * 2.29
        };

        scene.add(mesh);
        threeNodes.push(mesh);
        nodeMeshMap[node.id] = mesh;

        // High-DPI Billboard Text Sprite Label
        const sprite = createTextSprite(node.label, node.group, isDark);
        sprite.position.set(node.x3, node.y3 + radius + 11, node.z3);
        scene.add(sprite);
        threeSprites.push(sprite);
        mesh.userData.sprite = sprite;

        // Central query double-ring atmospheric aura
        if (node.group === 'query') {
          // Outer tilted aura ring
          const ringGeom1 = new THREE.RingGeometry(24, 27, 48);
          const ringMat1 = new THREE.MeshBasicMaterial({
            color: isDark ? 0x60a5fa : 0x3b82f6,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: isDark ? 0.50 : 0.40
          });
          queryAuraOuter = new THREE.Mesh(ringGeom1, ringMat1);
          queryAuraOuter.rotation.x = Math.PI / 3;
          scene.add(queryAuraOuter);

          // Inner counter-rotating aura ring
          const ringGeom2 = new THREE.RingGeometry(18, 20.5, 40);
          const ringMat2 = new THREE.MeshBasicMaterial({
            color: isDark ? 0x38bdf8 : 0x2563eb,
            side: THREE.DoubleSide,
            transparent: true,
            opacity: isDark ? 0.65 : 0.50
          });
          queryAuraInner = new THREE.Mesh(ringGeom2, ringMat2);
          queryAuraInner.rotation.x = -Math.PI / 4;
          queryAuraInner.rotation.z = Math.PI / 6;
          scene.add(queryAuraInner);
        }
      });

      // 3. Render 3D Curved Arcing Links & Continuous Photon Pulse Streams
      const activeLinks = links.filter(l => showRecommendations || l.type !== 'recommended');
      activeLinks.forEach(l => {
        const u = nodeMap[l.source];
        const v = nodeMap[l.target];
        const uMesh = nodeMeshMap[l.source];
        const vMesh = nodeMeshMap[l.target];
        if (!u || !v || !uMesh || !vMesh) return;

        const p1 = new THREE.Vector3(u.x3, u.y3, u.z3);
        const p2 = new THREE.Vector3(v.x3, v.y3, v.z3);
        const dist = p1.distanceTo(p2);

        // Curved 3D Quadratic Bezier Arc
        const mid = new THREE.Vector3().lerpVectors(p1, p2, 0.5);
        mid.y += Math.min(42, dist * 0.16 + 6);
        const curve = new THREE.QuadraticBezierCurve3(p1, mid, p2);
        const points = curve.getPoints(24);

        let lineColor = isDark ? 0x475569 : 0x94a3b8;
        let lineOpacity = 0.50;

        if (l.type === 'recommended') {
          lineColor = isDark ? 0xf97316 : 0xea580c;
          lineOpacity = 0.85;
        } else if (l.type === 'inter_coauthor') {
          lineColor = isDark ? 0x334155 : 0xcbd5e1;
          lineOpacity = 0.35;
        } else {
          lineColor = isDark ? 0x64748b : 0x475569;
          lineOpacity = Math.min(0.85, 0.45 + (l.weight || 1) * 0.15);
        }

        const lineGeom = new THREE.BufferGeometry().setFromPoints(points);
        const lineMat = new THREE.LineBasicMaterial({
          color: lineColor,
          transparent: true,
          opacity: lineOpacity,
          linewidth: 1
        });
        const lineMesh = new THREE.Line(lineGeom, lineMat);
        lineMesh.userData = {
          link: l,
          sourceId: l.source,
          targetId: l.target,
          uMesh: uMesh,
          vMesh: vMesh,
          baseOpacity: lineOpacity,
          baseColor: lineColor,
          curve: curve
        };
        scene.add(lineMesh);
        threeLinks.push(lineMesh);

        // Add animated traveling photon energy packets along curved arcs
        if (l.source === currentAuthorId || l.type === 'recommended') {
          const particleGeom = new THREE.SphereGeometry(2.2, 10, 10);
          const photonColor = l.type === 'recommended'
            ? (isDark ? 0xfb923c : 0xea580c)
            : (isDark ? 0x60a5fa : 0x2563eb);
          const particleMat = new THREE.MeshBasicMaterial({
            color: photonColor,
            transparent: true,
            opacity: 0.90
          });
          const particleMesh = new THREE.Mesh(particleGeom, particleMat);
          particleMesh.position.copy(p1);
          scene.add(particleMesh);

          const photonData = {
            mesh: particleMesh,
            curve: curve,
            offset: Math.random(),
            speed: 0.003 + Math.min(0.008, (l.weight || 1) * 0.002)
          };
          threeParticles.push(photonData);
          lineMesh.userData.photon = photonData;
        }
      });
    }

    // High-Resolution 512x128 Retina Canvas Sprite Labels
    function createTextSprite(text, group, isDark) {
      const canvas = document.createElement('canvas');
      const ctx = canvas.getContext('2d');
      canvas.width = 440;
      canvas.height = 96;

      ctx.clearRect(0, 0, canvas.width, canvas.height);

      // Frosted Glass Pill Background
      ctx.fillStyle = isDark ? 'rgba(15, 23, 42, 0.88)' : 'rgba(255, 255, 255, 0.94)';
      ctx.beginPath();
      ctx.roundRect(14, 12, 412, 72, 16);
      ctx.fill();

      // Border Color
      ctx.strokeStyle = group === 'query'
        ? (isDark ? '#38bdf8' : '#2563eb')
        : (group === 'recommended' ? (isDark ? '#fb923c' : '#ea580c') : (isDark ? '#334155' : '#cbd5e1'));
      ctx.lineWidth = group === 'query' ? 3.5 : 2.0;
      ctx.stroke();

      // Sharp Typography
      ctx.font = group === 'query'
        ? 'bold 28px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
        : 'bold 22px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif';
      ctx.fillStyle = isDark ? '#f8fafc' : '#0f172a';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(text, 220, 48);

      const texture = new THREE.CanvasTexture(canvas);
      texture.minFilter = THREE.LinearFilter;
      const spriteMat = new THREE.SpriteMaterial({ map: texture, transparent: true, depthWrite: false });
      const sprite = new THREE.Sprite(spriteMat);
      sprite.scale.set(52, 11.5, 1);
      return sprite;
    }

    // Organic 3D Animation Loop: Wave Drift, Rotating Rings, Pulse Streams
    function animateThree() {
      threeAnimId = requestAnimationFrame(animateThree);

      if (controls) controls.update();
      const t = threeClock ? threeClock.getElapsedTime() : Date.now() * 0.001;

      // 1. Organic Zero-Gravity Floating Motion
      if (threeFloating) {
        threeNodes.forEach(mesh => {
          const d = mesh.userData;
          if (!d) return;
          if (d.node.group === 'query') {
            mesh.position.y = Math.sin(t * (d.freqY || 1.2)) * (d.ampY || 1.8);
          } else {
            mesh.position.x = d.baseX + Math.sin(t * d.freqX + d.phiX) * d.ampX;
            mesh.position.y = d.baseY + Math.cos(t * d.freqY + d.phiY) * d.ampY;
            mesh.position.z = d.baseZ + Math.sin(t * d.freqZ + d.phiZ) * d.ampZ;
          }
          if (d.sprite) {
            d.sprite.position.set(mesh.position.x, mesh.position.y + d.origRadius + 11, mesh.position.z);
          }
        });

        // 2. Dynamic Curved Bezier Lines Connecting Floating Nodes
        threeLinks.forEach(line => {
          const uM = line.userData.uMesh;
          const vM = line.userData.vMesh;
          if (uM && vM) {
            const p1 = uM.position;
            const p2 = vM.position;
            const dist = p1.distanceTo(p2);
            const mid = new THREE.Vector3().lerpVectors(p1, p2, 0.5);
            mid.y += Math.min(42, dist * 0.16 + 6);
            const curve = new THREE.QuadraticBezierCurve3(p1, mid, p2);
            const pts = curve.getPoints(24);
            line.geometry.setFromPoints(pts);
            if (line.userData.photon) {
              line.userData.photon.curve = curve;
            }
          }
        });
      }

      // 3. Flowing Photon Particles along Curves
      threeParticles.forEach(p => {
        p.offset = (p.offset + p.speed) % 1.0;
        if (p.curve) {
          const pos = p.curve.getPoint(p.offset);
          p.mesh.position.copy(pos);
        }
      });

      // 4. Dual Atmospheric Aura Rings Rotation
      if (queryAuraOuter) queryAuraOuter.rotation.z += 0.007;
      if (queryAuraInner) queryAuraInner.rotation.z -= 0.011;

      // 5. Starfield Ambient Drift
      if (threeStarfield) {
        threeStarfield.rotation.y += 0.0003;
        threeStarfield.rotation.x += 0.0001;
      }

      renderer.render(scene, camera);
    }

    // 3D Raycasting, Spring Hover & Edge Highlighting
    function onThreePointerMove(e) {
      const rect = threeCanvas.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      raycaster.setFromCamera(mouse, camera);
      const intersects = raycaster.intersectObjects(threeNodes);

      if (intersects.length > 0) {
        const hit = intersects[0].object;
        if (hoveredThreeMesh !== hit) {
          resetThreeHover();
          hoveredThreeMesh = hit;
          hit.scale.set(1.28, 1.28, 1.28);
          hit.material.emissiveIntensity = 0.95;

          // Highlight connected edges & dim non-connected edges
          const hitId = hit.userData.node.id;
          threeLinks.forEach(line => {
            if (line.userData.sourceId === hitId || line.userData.targetId === hitId) {
              line.material.opacity = 0.95;
            } else {
              line.material.opacity = 0.10;
            }
          });
        }
        showTooltip(e, hit.userData.node);
      } else {
        if (hoveredThreeMesh) resetThreeHover();
        hideTooltip();
      }
    }

    function resetThreeHover() {
      if (hoveredThreeMesh) {
        hoveredThreeMesh.scale.set(1.0, 1.0, 1.0);
        hoveredThreeMesh.material.emissiveIntensity = document.documentElement.getAttribute('data-theme') === 'dark' ? 0.55 : 0.40;
        hoveredThreeMesh = null;
      }
      // Restore all link opacities
      threeLinks.forEach(line => {
        line.material.opacity = line.userData.baseOpacity || 0.50;
      });
    }

    function onThreeClick(e) {
      const rect = threeCanvas.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      raycaster.setFromCamera(mouse, camera);
      const intersects = raycaster.intersectObjects(threeNodes);

      if (intersects.length > 0) {
        const node = intersects[0].object.userData.node;
        if (node && node.id !== currentAuthorId) {
          loadAuthor(node.id);
          reset3DCamera();
        }
      }
    }

    function toggle3DFloating() {
      threeFloating = !threeFloating;
      const btn = document.getElementById('btnFloat');
      const icon = document.getElementById('floatIcon');
      if (btn) btn.classList.toggle('active', threeFloating);
      if (icon) icon.innerText = threeFloating ? '🌊' : '⏸️';
    }

    function toggle3DAutoRotate() {
      threeAutoRotate = !threeAutoRotate;
      if (controls) controls.autoRotate = threeAutoRotate;
      const btn = document.getElementById('btnAutoRotate');
      const icon = document.getElementById('autoRotateIcon');
      if (btn) btn.classList.toggle('active', threeAutoRotate);
      if (icon) icon.innerText = threeAutoRotate ? '🔄' : '⏸️';
    }

    function reset3DCamera() {
      if (!camera || !controls) return;
      const startPos = camera.position.clone();
      const targetPos = new THREE.Vector3(0, 160, 520);
      const startTime = performance.now();
      const duration = 600;

      function tweenCam(now) {
        const p = Math.min(1, (now - startTime) / duration);
        const ease = 0.5 - 0.5 * Math.cos(p * Math.PI);
        camera.position.lerpVectors(startPos, targetPos, ease);
        controls.target.set(0, 0, 0);
        if (p < 1) requestAnimationFrame(tweenCam);
      }
      requestAnimationFrame(tweenCam);
    }

    function set3DCameraPreset(preset) {
      if (!camera || !controls) return;
      const startPos = camera.position.clone();
      let targetPos;
      if (preset === 'top') targetPos = new THREE.Vector3(0, 580, 1);
      else if (preset === 'iso') targetPos = new THREE.Vector3(360, 260, 360);
      else targetPos = new THREE.Vector3(0, 160, 520);

      const startTime = performance.now();
      const duration = 500;
      function tweenCam(now) {
        const p = Math.min(1, (now - startTime) / duration);
        const ease = 0.5 - 0.5 * Math.cos(p * Math.PI);
        camera.position.lerpVectors(startPos, targetPos, ease);
        controls.target.set(0, 0, 0);
        if (p < 1) requestAnimationFrame(tweenCam);
      }
      requestAnimationFrame(tweenCam);
    }

    function resizeThree() {
      if (!renderer || !camera || !graphContainer) return;
      const width = graphContainer.clientWidth || 800;
      const height = graphContainer.clientHeight || 600;
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      renderer.setSize(width, height);
    }

    // 2D SVG Engine (Honed Force Simulation & Auto-Fit)
    // -------------------------------------------------------------------------
    function applyTransform() {
      if (!isFinite(view.x)) view.x = 0;
      if (!isFinite(view.y)) view.y = 0;
      if (!isFinite(view.scale) || view.scale <= 0) view.scale = 1.0;
      viewport.setAttribute('transform', `translate(${view.x.toFixed(2)}, ${view.y.toFixed(2)}) scale(${view.scale.toFixed(4)})`);
    }

    function animateViewTo(targetX, targetY, targetScale, duration = 260) {
      if (animFrameId) cancelAnimationFrame(animFrameId);
      const startX = view.x;
      const startY = view.y;
      const startScale = view.scale;
      const startTime = performance.now();

      function step(now) {
        const elapsed = now - startTime;
        const progress = Math.min(1, elapsed / duration);
        const ease = 1 - Math.pow(1 - progress, 3);

        view.x = startX + (targetX - startX) * ease;
        view.y = startY + (targetY - startY) * ease;
        view.scale = startScale + (targetScale - startScale) * ease;
        applyTransform();

        if (progress < 1) {
          animFrameId = requestAnimationFrame(step);
        } else {
          animFrameId = null;
        }
      }
      animFrameId = requestAnimationFrame(step);
    }

    function autoFitGraph(smooth = true) {
      const rect = svg.getBoundingClientRect();
      const parent = svg.parentElement;
      let width = Math.max(300, (rect && rect.width > 50) ? rect.width : (svg.clientWidth || (parent && parent.clientWidth) || 850));
      let height = Math.max(300, (rect && rect.height > 50) ? rect.height : (svg.clientHeight || (parent && parent.clientHeight) || 600));

      const activeNodes = (graphData.nodes || []).filter(n => (showRecommendations || n.group !== 'recommended') && isFinite(n.x) && isFinite(n.y));
      if (activeNodes.length === 0) {
        const tx = width / 2;
        const ty = height / 2;
        if (smooth) animateViewTo(tx, ty, 1.0, 240);
        else { view.x = tx; view.y = ty; view.scale = 1.0; applyTransform(); }
        return;
      }

      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      activeNodes.forEach(n => {
        if (n.x < minX) minX = n.x;
        if (n.x > maxX) maxX = n.x;
        if (n.y < minY) minY = n.y;
        if (n.y > maxY) maxY = n.y;
      });

      if (!isFinite(minX) || !isFinite(maxX)) { minX = -120; maxX = 120; }
      if (!isFinite(minY) || !isFinite(maxY)) { minY = -120; maxY = 120; }
      if (minX >= maxX) { minX -= 60; maxX += 60; }
      if (minY >= maxY) { minY -= 60; maxY += 60; }

      const padding = 70;
      const graphW = Math.max(160, (maxX - minX) + padding * 2);
      const graphH = Math.max(160, (maxY - minY) + padding * 2);
      const scaleX = width / graphW;
      const scaleY = height / graphH;
      const targetScale = Math.max(0.45, Math.min(1.40, Math.min(scaleX, scaleY)));

      const centerX = (minX + maxX) / 2;
      const centerY = (minY + maxY) / 2;

      let targetX = (width / 2) - (centerX * targetScale);
      let targetY = (height / 2) - (centerY * targetScale);
      if (!isFinite(targetX)) targetX = width / 2;
      if (!isFinite(targetY)) targetY = height / 2;

      if (smooth) {
        animateViewTo(targetX, targetY, targetScale, 260);
      } else {
        view.scale = targetScale;
        view.x = targetX;
        view.y = targetY;
        applyTransform();
      }
    }

    function initGraphLayout(animated = true) {
      if (simulationFrameId) cancelAnimationFrame(simulationFrameId);

      const nodes = graphData.nodes || [];
      const coauthors = nodes.filter(n => n.group === 'coauthor');
      const recs = nodes.filter(n => n.group === 'recommended');

      nodes.forEach(node => {
        node.vx = 0; node.vy = 0;
        if (node.group === 'query') {
          node.x = 0; node.y = 0;
          node.fixed = true;
        } else if (node.group === 'coauthor') {
          const idx = coauthors.indexOf(node);
          const total = Math.max(1, coauthors.length);
          const angle = (idx / total) * 2 * Math.PI;
          const r = 160 + (idx % 3) * 20;
          node.x = r * Math.cos(angle);
          node.y = r * Math.sin(angle);
          node.fixed = false;
        } else {
          const idx = recs.indexOf(node);
          const total = Math.max(1, recs.length);
          const angle = (idx / total) * 2 * Math.PI + 0.35;
          const r = 290 + (idx % 2) * 25;
          node.x = r * Math.cos(angle);
          node.y = r * Math.sin(angle);
          node.fixed = false;
        }
      });

      renderSvg();

      // Quick warm up
      for (let i = 0; i < 12; i++) {
        stepPhysicsSimulation(0.6 * Math.pow(0.92, i));
      }
      renderSvg();
      autoFitGraph(false);

      if (animated) {
        let frame = 0;
        const totalFrames = 28;
        function animStep() {
          frame++;
          const alpha = 0.5 * Math.pow(0.91, frame);
          stepPhysicsSimulation(alpha);
          updateSvgPositions();

          if (frame < totalFrames) {
            simulationFrameId = requestAnimationFrame(animStep);
          } else {
            simulationFrameId = null;
            autoFitGraph(true);
          }
        }
        simulationFrameId = requestAnimationFrame(animStep);
      }
    }

    function stepPhysicsSimulation(alpha) {
      const nodes = graphData.nodes || [];
      const links = (graphData.links || []).filter(l => showRecommendations || l.type !== 'recommended');
      const nodeMap = {};
      nodes.forEach(n => {
        nodeMap[n.id] = n;
        n.vx = 0; n.vy = 0;
        if (!isFinite(n.x)) n.x = 0;
        if (!isFinite(n.y)) n.y = 0;
      });

      // Pairwise repulsion
      for (let i = 0; i < nodes.length; i++) {
        for (let j = i + 1; j < nodes.length; j++) {
          const u = nodes[i];
          const v = nodes[j];
          let dx = v.x - u.x;
          let dy = v.y - u.y;
          let dist = Math.hypot(dx, dy);
          if (dist < 0.1) {
            dx = 1.0; dy = 1.0; dist = 1.414;
          }
          if (dist > 360) continue;
          const repForce = Math.min(22, (1400 / (dist * dist + 80))) * alpha;
          const fx = (dx / dist) * repForce;
          const fy = (dy / dist) * repForce;
          if (!u.fixed) { u.vx -= fx; u.vy -= fy; }
          if (!v.fixed) { v.vx += fx; v.vy += fy; }
        }
      }

      // Link attraction (Fixed spring direction: u moves toward v, v moves toward u)
      for (let k = 0; k < links.length; k++) {
        const l = links[k];
        const u = nodeMap[l.source];
        const v = nodeMap[l.target];
        if (!u || !v) continue;
        const dx = v.x - u.x;
        const dy = v.y - u.y;
        const dist = Math.hypot(dx, dy);
        if (dist < 0.1) continue;
        const targetDist = l.type === 'recommended' ? 290 : (l.type === 'inter_coauthor' ? 110 : 165);
        const springK = 0.05 * alpha;
        const force = (dist - targetDist) * springK;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        if (!u.fixed) { u.vx += fx; u.vy += fy; }
        if (!v.fixed) { v.vx -= fx; v.vy -= fy; }
      }

      // Concentric orbital guidance
      nodes.forEach(n => {
        if (n.fixed) return;
        const rTarget = n.group === 'recommended' ? 290 : 170;
        const rCurrent = Math.hypot(n.x, n.y) || 1;
        const radialForce = (rCurrent - rTarget) * 0.035 * alpha;
        n.vx -= (n.x / rCurrent) * radialForce;
        n.vy -= (n.y / rCurrent) * radialForce;
      });

      // Update positions with damping and coordinate bounding
      nodes.forEach(n => {
        if (!isFinite(n.vx)) n.vx = 0;
        if (!isFinite(n.vy)) n.vy = 0;
        if (!n.fixed) {
          n.x += Math.max(-20, Math.min(20, n.vx * 0.5));
          n.y += Math.max(-20, Math.min(20, n.vy * 0.5));
          n.x = Math.max(-420, Math.min(420, n.x));
          n.y = Math.max(-420, Math.min(420, n.y));
        }
        n.vx *= 0.5;
        n.vy *= 0.5;
      });
    }

    function updateSvgPositions() {
      const nodeMap = {};
      (graphData.nodes || []).forEach(n => { nodeMap[n.id] = n; });

      nodesLayer.querySelectorAll('.node-element').forEach(el => {
        const node = nodeMap[el.dataset.id];
        if (node && isFinite(node.x) && isFinite(node.y)) {
          el.setAttribute('transform', `translate(${node.x.toFixed(2)}, ${node.y.toFixed(2)})`);
        }
      });

      linksLayer.querySelectorAll('.link-element').forEach(line => {
        const u = nodeMap[line.dataset.source];
        const v = nodeMap[line.dataset.target];
        if (u && v && isFinite(u.x) && isFinite(u.y) && isFinite(v.x) && isFinite(v.y)) {
          line.setAttribute('x1', u.x.toFixed(2));
          line.setAttribute('y1', u.y.toFixed(2));
          line.setAttribute('x2', v.x.toFixed(2));
          line.setAttribute('y2', v.y.toFixed(2));
        }
      });
    }

    function renderSvg() {
      while (linksLayer.firstChild) linksLayer.removeChild(linksLayer.firstChild);
      while (nodesLayer.firstChild) nodesLayer.removeChild(nodesLayer.firstChild);

      const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
      const nodeMap = {};
      (graphData.nodes || []).forEach(n => {
        nodeMap[n.id] = n;
        if (!isFinite(n.x)) n.x = 0;
        if (!isFinite(n.y)) n.y = 0;
      });

      // Render Links
      const activeLinks = (graphData.links || []).filter(l => showRecommendations || l.type !== 'recommended');
      activeLinks.forEach(l => {
        const u = nodeMap[l.source];
        const v = nodeMap[l.target];
        if (!u || !v || !isFinite(u.x) || !isFinite(u.y) || !isFinite(v.x) || !isFinite(v.y)) return;

        const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        line.setAttribute('x1', u.x.toFixed(2));
        line.setAttribute('y1', u.y.toFixed(2));
        line.setAttribute('x2', v.x.toFixed(2));
        line.setAttribute('y2', v.y.toFixed(2));
        line.setAttribute('class', 'link-element');
        line.dataset.source = l.source;
        line.dataset.target = l.target;

        if (l.type === 'recommended') {
          line.setAttribute('stroke', isDark ? '#f97316' : '#ea580c');
          line.setAttribute('stroke-width', '2.5');
          line.setAttribute('stroke-dasharray', '6,4');
        } else if (l.type === 'inter_coauthor') {
          line.setAttribute('stroke', isDark ? '#334155' : '#cbd5e1');
          line.setAttribute('stroke-width', '1.2');
        } else {
          line.setAttribute('stroke', isDark ? '#64748b' : '#475569');
          line.setAttribute('stroke-width', Math.min(5, Math.max(1.5, 1.2 + (l.weight || 1) * 0.7)).toFixed(2));
        }

        line.addEventListener('mouseenter', (e) => showEdgeTooltip(e, l, u, v));
        line.addEventListener('mouseleave', hideTooltip);
        linksLayer.appendChild(line);
      });

      // Render Nodes
      (graphData.nodes || []).forEach(node => {
        if (!showRecommendations && node.group === 'recommended') return;
        if (!isFinite(node.x)) node.x = 0;
        if (!isFinite(node.y)) node.y = 0;

        const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        g.setAttribute('transform', `translate(${node.x.toFixed(2)}, ${node.y.toFixed(2)})`);
        g.setAttribute('class', 'node-element');
        g.setAttribute('tabindex', '0');
        g.setAttribute('role', 'button');
        g.setAttribute('aria-label', `${node.label}, ${node.institution}`);
        g.dataset.id = node.id;

        const circle = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
        circle.setAttribute('cx', '0');
        circle.setAttribute('cy', '0');
        circle.setAttribute('r', (node.val || 16));

        if (node.group === 'query') {
          circle.setAttribute('fill', isDark ? '#3b82f6' : '#2563eb');
          circle.setAttribute('stroke', isDark ? '#60a5fa' : '#1d4ed8');
          circle.setAttribute('stroke-width', '4');
        } else if (node.group === 'coauthor') {
          circle.setAttribute('fill', isDark ? '#10b981' : '#059669');
          circle.setAttribute('stroke', isDark ? '#34d399' : '#047857');
          circle.setAttribute('stroke-width', '2.5');
        } else {
          circle.setAttribute('fill', isDark ? '#f97316' : '#ea580c');
          circle.setAttribute('stroke', isDark ? '#fb923c' : '#c2410c');
          circle.setAttribute('stroke-width', '2.5');
          circle.setAttribute('stroke-dasharray', '4,2');
        }

        const text = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        text.textContent = node.label;
        text.setAttribute('class', node.group === 'query' ? 'node-label node-label-query' : 'node-label');
        text.setAttribute('y', ((node.val || 16) + 14));

        g.appendChild(circle);
        g.appendChild(text);

        g.addEventListener('mouseenter', (e) => {
          showTooltip(e, node);
          highlightEgoNetwork(node.id);
        });
        g.addEventListener('mouseleave', () => {
          hideTooltip();
          unhighlightEgoNetwork();
        });

        g.addEventListener('click', (e) => {
          e.stopPropagation();
          if (node.id !== currentAuthorId) {
            loadAuthor(node.id);
          }
        });

        g.addEventListener('mousedown', (e) => {
          e.stopPropagation();
          draggedNode = { node, el: g };
        });

        nodesLayer.appendChild(g);
      });
    }

    function highlightEgoNetwork(targetId) {
      hoveredNodeId = targetId;
      const connected = new Set([targetId]);
      (graphData.links || []).forEach(l => {
        if (!showRecommendations && l.type === 'recommended') return;
        if (l.source === targetId) connected.add(l.target);
        if (l.target === targetId) connected.add(l.source);
      });

      nodesLayer.querySelectorAll('.node-element').forEach(el => {
        if (connected.has(el.dataset.id)) {
          el.classList.remove('node-dimmed');
          if (el.dataset.id === targetId) el.classList.add('node-highlight');
        } else {
          el.classList.add('node-dimmed');
          el.classList.remove('node-highlight');
        }
      });

      linksLayer.querySelectorAll('.link-element').forEach(el => {
        if (el.dataset.source === targetId || el.dataset.target === targetId) {
          el.classList.remove('link-dimmed');
          el.classList.add('link-highlight');
        } else {
          el.classList.add('link-dimmed');
          el.classList.remove('link-highlight');
        }
      });
    }

    function unhighlightEgoNetwork() {
      hoveredNodeId = null;
      nodesLayer.querySelectorAll('.node-element').forEach(el => {
        el.classList.remove('node-dimmed');
        el.classList.remove('node-highlight');
      });
      linksLayer.querySelectorAll('.link-element').forEach(el => {
        el.classList.remove('link-dimmed');
        el.classList.remove('link-highlight');
      });
    }

    // SVG Pan & Zoom Event Handlers
    svg.addEventListener('mousedown', (e) => {
      if (draggedNode) return;
      isPanning = true;
      panStart = { x: e.clientX - view.x, y: e.clientY - view.y };
    });

    window.addEventListener('mousemove', (e) => {
      if (draggedNode) {
        const rect = svg.getBoundingClientRect();
        const mouseSvgX = (e.clientX - rect.left - view.x) / view.scale;
        const mouseSvgY = (e.clientY - rect.top - view.y) / view.scale;
        draggedNode.node.x = mouseSvgX;
        draggedNode.node.y = mouseSvgY;
        draggedNode.node.fixed = true;
        updateSvgPositions();
      } else if (isPanning) {
        view.x = e.clientX - panStart.x;
        view.y = e.clientY - panStart.y;
        applyTransform();
      }
    });

    window.addEventListener('mouseup', () => {
      isPanning = false;
      draggedNode = null;
    });

    svg.addEventListener('wheel', (e) => {
      e.preventDefault();
      const rect = svg.getBoundingClientRect();
      const mouseX = e.clientX - rect.left;
      const mouseY = e.clientY - rect.top;

      const zoomFactor = e.deltaY < 0 ? 1.15 : 0.87;
      const newScale = Math.max(0.25, Math.min(3.5, view.scale * zoomFactor));

      view.x = mouseX - (mouseX - view.x) * (newScale / view.scale);
      view.y = mouseY - (mouseY - view.y) * (newScale / view.scale);
      view.scale = newScale;
      applyTransform();
    }, { passive: false });

    function zoomIn() {
      if (graphMode === '3d' && controls) {
        controls.dollyIn(1.2);
        controls.update();
      } else {
        const rect = svg.getBoundingClientRect();
        const cx = rect.width / 2;
        const cy = rect.height / 2;
        const newScale = Math.min(3.5, view.scale * 1.25);
        animateViewTo(cx - (cx - view.x) * (newScale / view.scale), cy - (cy - view.y) * (newScale / view.scale), newScale, 200);
      }
    }

    function zoomOut() {
      if (graphMode === '3d' && controls) {
        controls.dollyOut(1.2);
        controls.update();
      } else {
        const rect = svg.getBoundingClientRect();
        const cx = rect.width / 2;
        const cy = rect.height / 2;
        const newScale = Math.max(0.25, view.scale * 0.8);
        animateViewTo(cx - (cx - view.x) * (newScale / view.scale), cy - (cy - view.y) * (newScale / view.scale), newScale, 200);
      }
    }

    function fitView() {
      if (graphMode === '3d') reset3DCamera();
      else autoFitGraph(true);
    }

    function resetLayout() {
      if (graphMode === '3d') {
        reset3DCamera();
      } else {
        initGraphLayout(true);
      }
    }

    function toggleRecommendations(btn) {
      showRecommendations = !showRecommendations;
      if (btn) {
        btn.innerText = showRecommendations ? 'Toggle Recommendations' : 'Show Recommendations';
      }
      if (graphMode === '3d') {
        buildThreeGraph(graphData);
      } else {
        renderSvg();
        autoFitGraph(true);
      }
    }

    // Tooltip Helpers
    function showTooltip(e, node) {
      tooltip.style.display = 'block';
      tooltip.style.left = (e.clientX + 14) + 'px';
      tooltip.style.top = (e.clientY + 14) + 'px';

      let groupBadge = '<span style="color:#2563eb; font-weight:700;">Focus Researcher</span>';
      if (node.group === 'coauthor') groupBadge = `<span style="color:#059669; font-weight:700;">Co-Author (Newman: ${node.weight || 1.0})</span>`;
      else if (node.group === 'recommended') groupBadge = `<span style="color:#ea580c; font-weight:700;">Prospective Match (${Math.round((node.hybrid_score || 0.85)*100)}%)</span>`;

      tooltip.innerHTML = `
        <div style="font-weight:700; font-size:13px; margin-bottom:2px;">${node.label}</div>
        <div style="font-size:11px; opacity:0.8; margin-bottom:6px;">${node.institution || 'Independent'}</div>
        <div style="font-size:11px; margin-bottom:4px;">${groupBadge}</div>
        ${node.rationale ? `<div style="font-size:11px; font-style:italic; opacity:0.85; margin-top:4px;">${node.rationale}</div>` : ''}
        <div style="font-size:10px; opacity:0.6; margin-top:6px;">Click node to pivot graph</div>
      `;
    }

    function showEdgeTooltip(e, l, u, v) {
      tooltip.style.display = 'block';
      tooltip.style.left = (e.clientX + 14) + 'px';
      tooltip.style.top = (e.clientY + 14) + 'px';

      if (l.type === 'recommended') {
        tooltip.innerHTML = `
          <div style="font-weight:700; font-size:12px; color:#ea580c;">Predicted Collaboration Link</div>
          <div style="font-size:11px; margin-top:2px;">${u.label} &harr; ${v.label}</div>
          <div style="font-size:11px; opacity:0.85; margin-top:4px;">Hybrid Score: <strong>${(l.score || 0).toFixed(4)}</strong></div>
        `;
      } else {
        tooltip.innerHTML = `
          <div style="font-weight:700; font-size:12px; color:var(--color-primary);">Observed Co-Authorship</div>
          <div style="font-size:11px; margin-top:2px;">${u.label} &harr; ${v.label}</div>
          <div style="font-size:11px; opacity:0.85; margin-top:4px;">Newman Weight: <strong>${(l.weight || 0).toFixed(3)}</strong> &middot; Joint Works: <strong>${l.papers_count || 1}</strong></div>
        `;
      }
    }

    function hideTooltip() {
      tooltip.style.display = 'none';
    }

    // -------------------------------------------------------------------------
    // Sidebar Content Renderers
    // -------------------------------------------------------------------------
    function switchSidebarTab(tabName, el) {
      document.querySelectorAll('.tab-item').forEach(btn => btn.classList.remove('active'));
      document.querySelectorAll('.sidebar-content').forEach(pane => pane.style.display = 'none');

      if (el) el.classList.add('active');
      const target = document.getElementById('tab-' + tabName);
      if (target) target.style.display = 'block';
    }

    function renderAuthorProfile(data) {
      document.getElementById('dossierName').innerText = data.name;
      document.getElementById('dossierAffil').innerText = (data.institutions || []).join(', ') || 'Independent';
      document.getElementById('metricWorks').innerText = (data.paper_count || 0).toLocaleString();
      document.getElementById('metricCollabs').innerText = (data.collaborator_count || 0).toLocaleString();
      document.getElementById('metricCitations').innerText = (data.total_citations || 0).toLocaleString();

      const orcidEl = document.getElementById('metricOrcid');
      if (data.orcid) {
        orcidEl.innerHTML = `<a href="${data.orcid}" target="_blank" style="color:var(--color-teal); text-decoration:none;">Verified &nearr;</a>`;
      } else {
        orcidEl.innerText = 'Unverified';
        orcidEl.style.color = 'var(--color-muted)';
      }

      // Topics
      const topicsContainer = document.getElementById('dossierTopics');
      topicsContainer.innerHTML = (data.topics || []).map(t => `
        <span class="topic-badge">${t.name} (${t.count})</span>
      `).join('');

      // Co-Authors Table
      const coauthorsTbody = document.getElementById('coauthorsTableBody');
      coauthorsTbody.innerHTML = (data.collaborators || []).slice(0, 8).map(c => `
        <tr>
          <td>
            <strong>${c.name}</strong>
            <div style="font-size:11px; color:var(--color-muted);">${c.institution || 'Independent'}</div>
          </td>
          <td><strong>${c.weight.toFixed(2)}</strong></td>
          <td>${c.papers_count}</td>
          <td>
            <button class="btn btn-primary btn-sm" onclick="loadAuthor('${c.author_id}')">Pivot Graph</button>
          </td>
        </tr>
      `).join('');

      // Papers Table
      const papersTbody = document.getElementById('papersTableBody');
      papersTbody.innerHTML = (data.papers || []).slice(0, 10).map(p => `
        <tr>
          <td><span style="font-family:monospace; font-weight:700;">${p.year || '—'}</span></td>
          <td><strong>${(p.citations || 0).toLocaleString()}</strong></td>
          <td>
            <div style="font-weight:600; color:var(--color-navy);">${p.title}</div>
            <div style="font-size:11px; color:var(--color-muted);">${p.venue || 'Corpus Publication'}</div>
          </td>
        </tr>
      `).join('');
    }

    // Modern React-Style Recommendations Card with Dual-Metric Meters
    function renderRecommendations(data) {
      const recs = data.recommendations || [];
      const container = document.getElementById('recommendationsList');
      if (!recs.length) {
        container.innerHTML = '<div style="color:var(--color-muted); font-size:12px; padding:20px 0;">No prospective recommendations found for this researcher.</div>';
        return;
      }

      container.innerHTML = recs.map(r => {
        const topicPct = Math.round((r.topic_similarity || 0) * 100);
        const aaScore = r.adamic_adar_score || 0;
        const normAA = Math.min(100, Math.round((aaScore / 6.0) * 100));
        const matchPct = Math.round((r.hybrid_score || 0.8) * 100);

        return `
          <div class="rec-card">
            <div class="rec-header">
              <div>
                <span class="rec-author-name" onclick="loadAuthor('${r.author_id}')">${r.name}</span>
                <div class="rec-author-affil">${r.institution || 'Independent'}</div>
              </div>
              <span class="rec-score-badge">${matchPct}% Match</span>
            </div>

            <!-- Dual-Metric Progress Meters -->
            <div class="rec-meter-container">
              <div class="rec-meter-row">
                <div class="rec-meter-header">
                  <span>Topic Alignment (60%)</span>
                  <span>${topicPct}%</span>
                </div>
                <div class="rec-meter-track">
                  <div class="rec-meter-fill meter-fill-topic" style="width: ${topicPct}%;"></div>
                </div>
              </div>
              <div class="rec-meter-row">
                <div class="rec-meter-header">
                  <span>Network Closure (40%)</span>
                  <span>${r.common_collaborators_count || 0} mutual</span>
                </div>
                <div class="rec-meter-track">
                  <div class="rec-meter-fill meter-fill-network" style="width: ${normAA}%;"></div>
                </div>
              </div>
            </div>

            <div class="rec-rationale">${r.recommendation_rationale}</div>

            ${r.shared_topics && r.shared_topics.length ? `
              <div style="display:flex; flex-wrap:wrap; gap:4px; margin-bottom:8px;">
                ${r.shared_topics.map(t => `<span class="topic-badge" style="font-size:10px; padding:2px 7px;">${t}</span>`).join('')}
              </div>
            ` : ''}

            <div class="rec-footer">
              <span style="font-size:11px; color:var(--color-muted);">Mutuals: ${(r.common_collaborators || []).slice(0, 2).join(', ') || 'Topological proximity'}</span>
              <button class="btn btn-primary btn-sm" onclick="loadAuthor('${r.author_id}')">Pivot Graph</button>
            </div>
          </div>
        `;
      }).join('');
    }

    // Communities Loader
    function renderCommunities(data) {
      const comms = data.communities || [];
      const container = document.getElementById('communitiesList');
      if (container && comms.length) {
        container.innerHTML = comms.map(c => `
          <div class="community-card">
            <div class="comm-header">
              <span class="comm-title">Community #${c.community_id}</span>
              <span class="comm-stats">${(c.size || c.author_count || 0).toLocaleString()} authors &middot; ${(c.internal_edges || 0).toLocaleString()} edges</span>
            </div>
            <div class="comm-leaders">${(c.leading_authors || c.leading_researchers || []).join(' &middot; ')}</div>
            <div class="comm-topics">${(c.core_topics || []).join(', ')}</div>
          </div>
        `).join('');
      }
    }

    // Figures Grid
    const FIGURE_METADATA = [
      { id: "fig1", filename: "fig1_pipeline_architecture.png", title: "Figure 1: Knowledge Graph Pipeline", desc: "End-to-end architecture from OpenAlex harvesting to hybrid recommender." },
      { id: "fig2", filename: "fig2_collaboration_network_topology.png", title: "Figure 2: Collaboration Network Topology", desc: "Spring-electrical visualization of 22,037 connected researchers and Louvain modularity clusters." },
      { id: "fig3", filename: "fig3_degree_and_weight_distributions.png", title: "Figure 3: Degree & Weight Scaling", desc: "Heavy-tailed power-law distribution of collaboration intensity (gamma = 2.14)." },
      { id: "fig4", filename: "fig4_community_structure_topics.png", title: "Figure 4: Disciplinary Topic Specialization", desc: "Topical distributions across modular research communities." },
      { id: "fig5", filename: "fig5_link_prediction_roc_pr.png", title: "Figure 5: Recommender Model Benchmarking", desc: "ROC-AUC (0.894) and PR-AUC curves for hybrid link prediction model." },
      { id: "fig6", filename: "fig6_ablation_weights_grid.png", title: "Figure 6: Parameter Sensitivity Grid", desc: "Performance sweep across alpha parameter space." },
      { id: "fig7", filename: "fig7_ego_network_case_study.png", title: "Figure 7: Case Study Ego-Network", desc: "Observed co-authors and predicted triadic collaborators for benchmark researchers." }
    ];

    function initFiguresGrid() {
      const grid = document.getElementById('figuresGrid');
      if (!grid) return;
      grid.innerHTML = FIGURE_METADATA.map((fig, idx) => `
        <div class="figure-card" onclick="openFigureModal('${fig.filename}', '${fig.title}', '${fig.desc}', ${idx})">
          <div style="position: relative; overflow: hidden; border-radius: 8px 8px 0 0; background: var(--bg-subtle);">
            <img class="figure-thumb" src="/api/figures/${fig.filename}" alt="${fig.title}" loading="lazy"
                 onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';" />
            <div style="display: none; height: 160px; align-items: center; justify-content: center; background: var(--bg-subtle); color: var(--color-muted); font-size: 13px; font-weight: 600; text-align: center; padding: 12px;">
              📊 ${fig.title}
            </div>
          </div>
          <div class="figure-info">
            <div class="figure-title">${fig.title}</div>
            <div class="figure-desc">${fig.desc}</div>
          </div>
        </div>
      `).join('');
    }

    let currentModalFigIdx = 0;
    function openFigureModal(filename, title, desc, idx = 0) {
      currentModalFigIdx = idx;
      document.getElementById('modalFigTitle').innerText = title;
      document.getElementById('modalFigDesc').innerText = desc;
      const img = document.getElementById('modalFigImg');
      img.src = '/api/figures/' + filename;
      document.getElementById('figModal').style.display = 'flex';
    }

    function closeFigureModal() {
      document.getElementById('figModal').style.display = 'none';
    }

    // Modal Keyboard Navigation
    window.addEventListener('keydown', (e) => {
      const modal = document.getElementById('figModal');
      if (modal && modal.style.display === 'flex') {
        if (e.key === 'Escape') closeFigureModal();
        else if (e.key === 'ArrowRight') {
          currentModalFigIdx = (currentModalFigIdx + 1) % FIGURE_METADATA.length;
          const fig = FIGURE_METADATA[currentModalFigIdx];
          openFigureModal(fig.filename, fig.title, fig.desc, currentModalFigIdx);
        } else if (e.key === 'ArrowLeft') {
          currentModalFigIdx = (currentModalFigIdx - 1 + FIGURE_METADATA.length) % FIGURE_METADATA.length;
          const fig = FIGURE_METADATA[currentModalFigIdx];
          openFigureModal(fig.filename, fig.title, fig.desc, currentModalFigIdx);
        }
      } else {
        if (e.key === ' ' && !e.target.matches('input, textarea')) {
          e.preventDefault();
          toggle3DAutoRotate();
        } else if (e.key.toLowerCase() === 'f' && !e.target.matches('input, textarea')) {
          e.preventDefault();
          toggle3DFloating();
        }
      }
    });

    function openFigureModal(filename, title, desc) {
      document.getElementById('modalFigTitle').innerText = title;
      document.getElementById('modalFigDesc').innerText = desc;
      document.getElementById('modalFigImg').src = '/api/figures/' + filename;
      document.getElementById('figModal').style.display = 'flex';
    }

    function closeFigureModal() {
      document.getElementById('figModal').style.display = 'none';
    }

    // -------------------------------------------------------------------------
    // Author Loader & Search
    // -------------------------------------------------------------------------
    function loadAuthor(authorId) {
      currentAuthorId = authorId;
      hideTooltip();

      // If requested author matches embedded default, immediately show embedded data while fetching
      if (typeof DEFAULT_DATA !== 'undefined' && DEFAULT_DATA.profile && DEFAULT_DATA.profile.author_id === authorId) {
        renderAuthorProfile(DEFAULT_DATA.profile);
        renderRecommendations(DEFAULT_DATA.recs);
        graphData = JSON.parse(JSON.stringify(DEFAULT_DATA.graph));
        if (graphMode === '3d') buildThreeGraph(graphData);
        else { renderSvg(); autoFitGraph(true); }
      }

      // 1. Fetch Profile
      fetch('/api/authors/' + authorId)
        .then(res => res.json())
        .then(data => {
          if (data && data.name) renderAuthorProfile(data);
        })
        .catch(err => console.warn('Author profile fetch offline:', err));

      // 2. Fetch Graph Data
      fetch('/api/authors/' + authorId + '/graph')
        .then(res => res.json())
        .then(data => {
          if (!data || !data.nodes) return;
          graphData = data;
          const queryNode = data.nodes.find(n => n.group === 'query') || data.nodes[0];
          document.getElementById('networkTitleText').innerText = `${queryNode ? queryNode.label : 'Author'} — Ego-Network`;
          document.getElementById('networkStatsText').innerText = `${(data.nodes || []).length} Nodes · ${(data.links || []).length} Edges`;
          
          if (graphMode === '3d') {
            buildThreeGraph(data);
          } else {
            initGraphLayout(true);
          }
        })
        .catch(err => console.warn('Author graph fetch offline:', err));

      // 3. Fetch Recommendations
      fetch('/api/authors/' + authorId + '/recommendations?k=5')
        .then(res => res.json())
        .then(data => {
          if (data && data.recommendations) renderRecommendations(data);
        })
        .catch(err => console.warn('Recommendations fetch offline:', err));
    }

    // Search Autocomplete
    const searchInput = document.getElementById('authorSearchInput');
    const searchDropdown = document.getElementById('searchDropdown');
    let searchTimeout = null;

    searchInput.addEventListener('input', (e) => {
      const q = e.target.value.trim();
      clearTimeout(searchTimeout);
      if (q.length < 2) {
        searchDropdown.style.display = 'none';
        return;
      }
      searchTimeout = setTimeout(() => {
        fetch('/api/search?q=' + encodeURIComponent(q) + '&limit=8')
          .then(res => res.json())
          .then(results => {
            if (!results || !results.length) {
              searchDropdown.innerHTML = '<div style="padding:10px 12px; font-size:12px; color:var(--color-muted);">No researchers found matching query.</div>';
              searchDropdown.style.display = 'block';
              return;
            }
            searchDropdown.innerHTML = results.map(r => `
              <div class="search-item" onclick="selectSearchAuthor('${r.author_id}')">
                <span class="search-item-name">${r.name}</span>
                <span class="search-item-meta">${r.institution || 'Independent'} &middot; ${r.paper_count} works</span>
              </div>
            `).join('');
            searchDropdown.style.display = 'block';
          })
          .catch(err => console.warn('Search query error:', err));
      }, 160);
    });

    function selectSearchAuthor(authorId) {
      searchDropdown.style.display = 'none';
      searchInput.value = '';
      loadAuthor(authorId);
    }

    function triggerSearch() {
      const q = searchInput.value.trim();
      if (!q) return;
      fetch('/api/search?q=' + encodeURIComponent(q) + '&limit=1')
        .then(res => res.json())
        .then(results => {
          if (results && results.length) {
            selectSearchAuthor(results[0].author_id);
          }
        });
    }

    searchInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') triggerSearch();
    });

    // Global Key Shortcut '/' for Search
    window.addEventListener('keydown', (e) => {
      if (e.key === '/' && document.activeElement !== searchInput) {
        e.preventDefault();
        searchInput.focus();
      } else if (e.key === 'Escape') {
        searchDropdown.style.display = 'none';
        closeFigureModal();
      } else if (e.code === 'Space' && graphMode === '3d' && document.activeElement !== searchInput) {
        e.preventDefault();
        toggle3DAutoRotate();
      }
    });

    document.addEventListener('click', (e) => {
      if (!e.target.closest('.search-wrapper')) {
        searchDropdown.style.display = 'none';
      }
    });

    // -------------------------------------------------------------------------
    // App Bootstrap: Reliable Initial Render & Three.js Init
    // -------------------------------------------------------------------------
    function initDashboard() {
      initTheme();
      initFiguresGrid();

      // Render instant pre-baked default data
      if (typeof DEFAULT_DATA !== 'undefined' && DEFAULT_DATA.graph) {
        graphData = JSON.parse(JSON.stringify(DEFAULT_DATA.graph));
        const queryNode = (graphData.nodes || []).find(n => n.group === 'query') || (graphData.nodes && graphData.nodes[0]);
        document.getElementById('networkTitleText').innerText = `${queryNode ? queryNode.label : 'Author'} — Ego-Network`;
        document.getElementById('networkStatsText').innerText = `${(graphData.nodes || []).length} Nodes · ${(graphData.links || []).length} Edges`;
        renderAuthorProfile(DEFAULT_DATA.profile);
        renderRecommendations(DEFAULT_DATA.recs);
        renderCommunities(DEFAULT_DATA.comms);
      }

      // Initialize Three.js 3D Universe
      initThreeScene();

      // Fetch live communities
      fetch('/api/communities')
        .then(res => res.json())
        .then(data => renderCommunities(data))
        .catch(err => console.warn('Communities fetch error:', err));

      // Fetch live Luke Zettlemoyer profile & network
      loadAuthor('A5067919401');

      // Zero-lag ResizeObserver
      if (window.ResizeObserver && graphContainer) {
        const ro = new ResizeObserver(() => {
          if (graphMode === '3d') resizeThree();
          else autoFitGraph(false);
        });
        ro.observe(graphContainer);
      }
    }

    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', initDashboard);
    } else {
      initDashboard();
    }
  </script>
</body>
</html>
"""

INDEX_FILE = os.path.join(os.path.dirname(__file__), "index.html")

@app.get("/", response_class=HTMLResponse)
def index():
    if os.path.exists(INDEX_FILE):
        with open(INDEX_FILE, "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read(), status_code=200)
    return HTMLResponse(content=HTML_PAGE, status_code=200)

if __name__ == "__main__":
    uvicorn.run("src.dashboard.app:app", host="127.0.0.1", port=8000, reload=True)
