"""
Render benchmark SVGs strictly from benchmark-results.json.
Zero hardcoded measurement literals: all metrics, deltas, hardware,
and dates are dynamically read from the versioned dataset.
"""

import json
import os

COMPANION_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_PATH = os.path.join(COMPANION_DIR, "benchmark-results.json")

# Target output directory in the web repository
WEB_ASSETS_DIR = os.path.abspath(os.path.join(COMPANION_DIR, "../../../../../stack-practices-web/public/assets/images"))

FONT_STACK = "Inter, Segoe UI, -apple-system, BlinkMacSystemFont, Arial, sans-serif"


def load_dataset() -> dict:
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def render_svg(data: dict, lang: str = "en", mobile: bool = False) -> str:
    is_es = lang == "es"
    meta = data["metadata"]
    exp = data["experiments"]

    ttft = exp["ttft_cold_vs_warm"]
    tput = exp["throughput_raw_vs_pydantic"]
    vram = exp["vram_by_context_window"]["context_windows"]

    cold_ttft = ttft["cold_start"]["median_ttft_sec"]
    cold_load = ttft["cold_start"]["median_load_duration_sec"]
    warm_ttft = ttft["warm_start"]["median_ttft_sec"]
    warm_ratio = ttft["speedup_ratio_warm_vs_cold"]

    raw_tput = tput["raw_text"]["median_tokens_per_second"]
    struct_tput = tput["pydantic_json"]["median_tokens_per_second"]
    overhead_pct = tput["grammar_decoding_overhead_pct"]

    vram_2k = vram["2048"]["size_vram_gb"]
    vram_8k = vram["8192"]["size_vram_gb"]
    delta_8k_mb = vram["8192"]["delta_over_2048_mb"]
    vram_16k = vram["16384"]["size_vram_gb"]
    delta_16k_mb = vram["16384"]["delta_over_2048_mb"]

    gpu_label = meta["gpu"].split(",")[0].strip()
    measured_date = meta["date"]

    if not mobile:
        width = 1120
        height = 540

        title = (
            f"Inferencia local con Ollama: métricas en {gpu_label}"
            if is_es
            else f"Local Ollama Inference: Measured Benchmarks on {gpu_label}"
        )
        subtitle = (
            f"Mediciones reales sobre Llama 3.2 3B (Q4_K_M). Mediana de {ttft['runs_count']} corridas. Arranque en frío penalizado por carga SSD; decodificación Pydantic añade {overhead_pct}% de sobrecarga."
            if is_es
            else f"Real measurements on Llama 3.2 3B (Q4_K_M). Median of {ttft['runs_count']} runs. Cold starts incur SSD weight offload; Pydantic decoding adds {overhead_pct}% overhead."
        )
        source_note = (
            f"Fuente: harness reproducible en companion repo. Hardware: {gpu_label}, {meta['cpu'].split(',')[0].strip()}, RAM: {meta['ram_gb']}GB. Fecha: {measured_date}."
            if is_es
            else f"Source: reproducible companion harness. Hardware: {gpu_label}, {meta['cpu'].split(',')[0].strip()}, RAM: {meta['ram_gb']}GB. Date: {measured_date}."
        )

        card_w = 320
        c1_x, c2_x, c3_x = 40, 400, 760
        card_y = 130
        card_h = 340

        c1_title = "1. Tiempo a primer token (TTFT)" if is_es else "1. Time to First Token (TTFT)"
        c1_desc = "Impacto del parámetro keep_alive" if is_es else "Impact of keep_alive parameter"

        c2_title = "2. Velocidad de generación" if is_es else "2. Generation Throughput"
        c2_desc = "Texto libre vs Pydantic JSON" if is_es else "Raw text vs Pydantic JSON"

        c3_title = "3. Huella de VRAM por contexto" if is_es else "3. VRAM Footprint by num_ctx"
        c3_desc = "Asignación de memoria KV-cache" if is_es else "KV-cache memory allocation"

        warm_ms = int(warm_ttft * 1000)

        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">
  <rect width="100%" height="100%" fill="#ffffff" />
  
  <!-- Header -->
  <text x="40" y="44" font-size="24" fill="#0f172a" font-weight="700" font-family="{FONT_STACK}">{title}</text>
  <text x="40" y="78" font-size="14" fill="#64748b" font-weight="400" font-family="{FONT_STACK}">{subtitle}</text>
  
  <!-- Card 1: TTFT -->
  <rect x="{c1_x}" y="{card_y}" width="{card_w}" height="{card_h}" rx="8" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="{c1_x + 20}" y="{card_y + 35}" font-size="16" fill="#0f172a" font-weight="700" font-family="{FONT_STACK}">{c1_title}</text>
  <text x="{c1_x + 20}" y="{card_y + 58}" font-size="12" fill="#64748b" font-family="{FONT_STACK}">{c1_desc}</text>
  
  <!-- Bar 1A: Warm start -->
  <text x="{c1_x + 20}" y="{card_y + 105}" font-size="12" fill="#334155" font-weight="600" font-family="{FONT_STACK}">Warm start (keep_alive="5m")</text>
  <rect x="{c1_x + 20}" y="{card_y + 115}" width="28" height="26" rx="4" fill="#10b981" />
  <text x="{c1_x + 58}" y="{card_y + 133}" font-size="13" fill="#047857" font-weight="700" font-family="{FONT_STACK}">{warm_ttft}s ({warm_ms}ms)</text>
  
  <!-- Bar 1B: Cold start -->
  <text x="{c1_x + 20}" y="{card_y + 175}" font-size="12" fill="#334155" font-weight="600" font-family="{FONT_STACK}">Cold start (keep_alive=0 / evicted)</text>
  <rect x="{c1_x + 20}" y="{card_y + 185}" width="220" height="26" rx="4" fill="#f43f5e" />
  <text x="{c1_x + 20}" y="{card_y + 228}" font-size="13" fill="#be123c" font-weight="700" font-family="{FONT_STACK}">{cold_ttft}s (SSD layer swap: {cold_load}s)</text>
  
  <!-- Callout 1 -->
  <rect x="{c1_x + 20}" y="{card_y + 252}" width="{card_w - 40}" height="64" rx="6" fill="#ecfdf5" stroke="#a7f3d0" stroke-width="1" />
  <text x="{c1_x + 32}" y="{card_y + 277}" font-size="12" fill="#065f46" font-weight="700" font-family="{FONT_STACK}">{warm_ratio}x {"más rápido en warm start" if is_es else "faster on warm start"}</text>
  <text x="{c1_x + 32}" y="{card_y + 298}" font-size="11" fill="#047857" font-family="{FONT_STACK}">{"VRAM retiene pesos; evita relectura SSD" if is_es else "VRAM retains weights; eliminates disk load"}</text>

  <!-- Card 2: Throughput -->
  <rect x="{c2_x}" y="{card_y}" width="{card_w}" height="{card_h}" rx="8" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="{c2_x + 20}" y="{card_y + 35}" font-size="16" fill="#0f172a" font-weight="700" font-family="{FONT_STACK}">{c2_title}</text>
  <text x="{c2_x + 20}" y="{card_y + 58}" font-size="12" fill="#64748b" font-family="{FONT_STACK}">{c2_desc}</text>
  
  <!-- Bar 2A: Raw stream -->
  <text x="{c2_x + 20}" y="{card_y + 105}" font-size="12" fill="#334155" font-weight="600" font-family="{FONT_STACK}">{"Streaming de texto libre" if is_es else "Raw unconstrained stream"}</text>
  <rect x="{c2_x + 20}" y="{card_y + 115}" width="230" height="26" rx="4" fill="#2563eb" />
  <text x="{c2_x + 20}" y="{card_y + 155}" font-size="13" fill="#1d4ed8" font-weight="700" font-family="{FONT_STACK}">{raw_tput} tokens / seg</text>
  
  <!-- Bar 2B: Pydantic -->
  <text x="{c2_x + 20}" y="{card_y + 185}" font-size="12" fill="#334155" font-weight="600" font-family="{FONT_STACK}">{"JSON estructurado (Pydantic v2)" if is_es else "Pydantic v2 constrained JSON"}</text>
  <rect x="{c2_x + 20}" y="{card_y + 195}" width="155" height="26" rx="4" fill="#6366f1" />
  <text x="{c2_x + 20}" y="{card_y + 235}" font-size="13" fill="#4338ca" font-weight="700" font-family="{FONT_STACK}">{struct_tput} tokens / seg (-{overhead_pct}%)</text>
  
  <!-- Callout 2 -->
  <rect x="{c2_x + 20}" y="{card_y + 252}" width="{card_w - 40}" height="64" rx="6" fill="#eef2ff" stroke="#c7d2fe" stroke-width="1" />
  <text x="{c2_x + 32}" y="{card_y + 277}" font-size="12" fill="#3730a3" font-weight="700" font-family="{FONT_STACK}">{"100% JSON garantizado por gramática" if is_es else "100% valid JSON via grammar mask"}</text>
  <text x="{c2_x + 32}" y="{card_y + 298}" font-size="11" fill="#4338ca" font-family="{FONT_STACK}">{"Cero reintentos por formato inválido" if is_es else "Zero parse retries or regex fixes"}</text>

  <!-- Card 3: VRAM Context -->
  <rect x="{c3_x}" y="{card_y}" width="{card_w}" height="{card_h}" rx="8" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="{c3_x + 20}" y="{card_y + 35}" font-size="16" fill="#0f172a" font-weight="700" font-family="{FONT_STACK}">{c3_title}</text>
  <text x="{c3_x + 20}" y="{card_y + 58}" font-size="12" fill="#64748b" font-family="{FONT_STACK}">{c3_desc}</text>
  
  <!-- Bar 3A: 2048 ctx -->
  <text x="{c3_x + 20}" y="{card_y + 105}" font-size="12" fill="#334155" font-weight="600" font-family="{FONT_STACK}">num_ctx: 2048 (default)</text>
  <rect x="{c3_x + 20}" y="{card_y + 115}" width="130" height="22" rx="4" fill="#0ea5e9" />
  <text x="{c3_x + 160}" y="{card_y + 131}" font-size="12" fill="#0369a1" font-weight="700" font-family="{FONT_STACK}">{vram_2k} GB VRAM</text>
  
  <!-- Bar 3B: 8192 ctx -->
  <text x="{c3_x + 20}" y="{card_y + 155}" font-size="12" fill="#334155" font-weight="600" font-family="{FONT_STACK}">num_ctx: 8192 (4x context)</text>
  <rect x="{c3_x + 20}" y="{card_y + 165}" width="165" height="22" rx="4" fill="#0284c7" />
  <text x="{c3_x + 195}" y="{card_y + 181}" font-size="12" fill="#0369a1" font-weight="700" font-family="{FONT_STACK}">{vram_8k} GB (+{delta_8k_mb} MB)</text>
  
  <!-- Bar 3C: 16384 ctx -->
  <text x="{c3_x + 20}" y="{card_y + 205}" font-size="12" fill="#334155" font-weight="600" font-family="{FONT_STACK}">num_ctx: 16384 (8x context)</text>
  <rect x="{c3_x + 20}" y="{card_y + 215}" width="205" height="22" rx="4" fill="#0369a1" />
  <text x="{c3_x + 20}" y="{card_y + 252}" font-size="12" fill="#0c4a6e" font-weight="700" font-family="{FONT_STACK}">{vram_16k} GB (+{delta_16k_mb} MB KV-cache)</text>
  
  <!-- Callout 3 -->
  <rect x="{c3_x + 20}" y="{card_y + 268}" width="{card_w - 40}" height="48" rx="6" fill="#f0f9ff" stroke="#bae6fd" stroke-width="1" />
  <text x="{c3_x + 32}" y="{card_y + 297}" font-size="11" fill="#0369a1" font-family="{FONT_STACK}">{"Memoria KV-cache escala con num_ctx" if is_es else "KV-cache memory scales with num_ctx"}</text>

  <!-- Footer -->
  <text x="40" y="{height - 22}" font-size="11" fill="#94a3b8" font-family="{FONT_STACK}">{source_note}</text>
</svg>"""
    else:
        # Mobile layout: vertical stack of 3 cards
        width = 430
        height = 840

        title = (
            f"Ollama local: métricas en {gpu_label}"
            if is_es
            else f"Local Ollama: Benchmarks on {gpu_label}"
        )
        subtitle = (
            f"Mediciones en Llama 3.2 3B ({ttft['runs_count']} corridas). Warm vs cold y costo Pydantic."
            if is_es
            else f"Measurements on Llama 3.2 3B ({ttft['runs_count']} runs). Warm vs cold &amp; Pydantic cost."
        )
        source_note = (
            f"Fuente: dataset companion. Hardware: {gpu_label}. Fecha: {measured_date}."
            if is_es
            else f"Source: companion dataset. Hardware: {gpu_label}. Date: {measured_date}."
        )

        c_x = 20
        c_w = 390
        c_h = 210
        y1 = 110
        y2 = 335
        y3 = 560
        warm_ms = int(warm_ttft * 1000)

        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">
  <rect width="100%" height="100%" fill="#ffffff" />
  
  <!-- Header -->
  <text x="20" y="38" font-size="17" fill="#0f172a" font-weight="700" font-family="{FONT_STACK}">{title}</text>
  <text x="20" y="64" font-size="12" fill="#64748b" font-weight="400" font-family="{FONT_STACK}">{subtitle}</text>
  
  <!-- Card 1: TTFT -->
  <rect x="{c_x}" y="{y1}" width="{c_w}" height="{c_h}" rx="8" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="{c_x + 16}" y="{y1 + 28}" font-size="14" fill="#0f172a" font-weight="700" font-family="{FONT_STACK}">{"1. Tiempo a primer token (TTFT)" if is_es else "1. Time to First Token (TTFT)"}</text>
  <text x="{c_x + 16}" y="{y1 + 48}" font-size="11" fill="#64748b" font-family="{FONT_STACK}">{"Warm start vs cold start" if is_es else "Warm start vs cold start"}</text>
  
  <text x="{c_x + 16}" y="{y1 + 80}" font-size="11" fill="#334155" font-weight="600" font-family="{FONT_STACK}">Warm start (keep_alive="5m")</text>
  <rect x="{c_x + 16}" y="{y1 + 88}" width="28" height="20" rx="4" fill="#10b981" />
  <text x="{c_x + 55}" y="{y1 + 103}" font-size="12" fill="#047857" font-weight="700" font-family="{FONT_STACK}">{warm_ttft}s ({warm_ms}ms)</text>
  
  <text x="{c_x + 16}" y="{y1 + 130}" font-size="11" fill="#334155" font-weight="600" font-family="{FONT_STACK}">Cold start (keep_alive=0)</text>
  <rect x="{c_x + 16}" y="{y1 + 138}" width="240" height="20" rx="4" fill="#f43f5e" />
  <text x="{c_x + 16}" y="{y1 + 172}" font-size="12" fill="#be123c" font-weight="700" font-family="{FONT_STACK}">{cold_ttft}s (SSD load: {cold_load}s)</text>
  <text x="{c_x + 16}" y="{y1 + 194}" font-size="11" fill="#047857" font-weight="600" font-family="{FONT_STACK}">{"→ " + str(warm_ratio) + "x más veloz al mantener modelo en VRAM" if is_es else "→ " + str(warm_ratio) + "x faster by keeping model in VRAM"}</text>

  <!-- Card 2: Throughput -->
  <rect x="{c_x}" y="{y2}" width="{c_w}" height="{c_h}" rx="8" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="{c_x + 16}" y="{y2 + 28}" font-size="14" fill="#0f172a" font-weight="700" font-family="{FONT_STACK}">{"2. Velocidad de generación (tok/s)" if is_es else "2. Generation Throughput (tok/s)"}</text>
  <text x="{c_x + 16}" y="{y2 + 48}" font-size="11" fill="#64748b" font-family="{FONT_STACK}">{"Texto libre vs Pydantic JSON" if is_es else "Raw text vs Pydantic JSON"}</text>
  
  <text x="{c_x + 16}" y="{y2 + 80}" font-size="11" fill="#334155" font-weight="600" font-family="{FONT_STACK}">{"Streaming texto libre" if is_es else "Raw unconstrained stream"}</text>
  <rect x="{c_x + 16}" y="{y2 + 88}" width="260" height="20" rx="4" fill="#2563eb" />
  <text x="{c_x + 16}" y="{y2 + 122}" font-size="12" fill="#1d4ed8" font-weight="700" font-family="{FONT_STACK}">{raw_tput} tokens / seg</text>
  
  <text x="{c_x + 16}" y="{y2 + 145}" font-size="11" fill="#334155" font-weight="600" font-family="{FONT_STACK}">Pydantic v2 JSON Schema</text>
  <rect x="{c_x + 16}" y="{y2 + 153}" width="175" height="20" rx="4" fill="#6366f1" />
  <text x="{c_x + 16}" y="{y2 + 188}" font-size="12" fill="#4338ca" font-weight="700" font-family="{FONT_STACK}">{struct_tput} tokens / seg (-{overhead_pct}%)</text>
  <text x="{c_x + 16}" y="{y2 + 204}" font-size="10" fill="#3730a3" font-family="{FONT_STACK}">{"100% JSON garantizado por máscara de logits" if is_es else "100% valid JSON guaranteed by grammar mask"}</text>

  <!-- Card 3: VRAM Context -->
  <rect x="{c_x}" y="{y3}" width="{c_w}" height="{c_h}" rx="8" fill="#f8fafc" stroke="#e2e8f0" stroke-width="1.5" />
  <text x="{c_x + 16}" y="{y3 + 28}" font-size="14" fill="#0f172a" font-weight="700" font-family="{FONT_STACK}">{"3. Huella VRAM por ventana de contexto" if is_es else "3. VRAM Footprint by num_ctx"}</text>
  <text x="{c_x + 16}" y="{y3 + 48}" font-size="11" fill="#64748b" font-family="{FONT_STACK}">{"Impacto en memoria KV-cache" if is_es else "KV-cache memory impact"}</text>
  
  <text x="{c_x + 16}" y="{y3 + 78}" font-size="11" fill="#334155" font-weight="600" font-family="{FONT_STACK}">num_ctx: 2048 (default)</text>
  <rect x="{c_x + 16}" y="{y3 + 86}" width="140" height="18" rx="4" fill="#0ea5e9" />
  <text x="{c_x + 165}" y="{y3 + 100}" font-size="11" fill="#0369a1" font-weight="700" font-family="{FONT_STACK}">{vram_2k} GB VRAM</text>
  
  <text x="{c_x + 16}" y="{y3 + 120}" font-size="11" fill="#334155" font-weight="600" font-family="{FONT_STACK}">num_ctx: 8192 (4x context)</text>
  <rect x="{c_x + 16}" y="{y3 + 128}" width="180" height="18" rx="4" fill="#0284c7" />
  <text x="{c_x + 16}" y="{y3 + 158}" font-size="11" fill="#0369a1" font-weight="700" font-family="{FONT_STACK}">{vram_8k} GB (+{delta_8k_mb} MB)</text>
  
  <text x="{c_x + 16}" y="{y3 + 176}" font-size="11" fill="#334155" font-weight="600" font-family="{FONT_STACK}">num_ctx: 16384 (8x context)</text>
  <rect x="{c_x + 16}" y="{y3 + 184}" width="220" height="18" rx="4" fill="#0369a1" />
  <text x="{c_x + 16}" y="{y3 + 214}" font-size="11" fill="#0c4a6e" font-weight="700" font-family="{FONT_STACK}">{vram_16k} GB (+{delta_16k_mb} MB KV-cache)</text>

  <!-- Footer -->
  <text x="20" y="{height - 18}" font-size="10" fill="#94a3b8" font-family="{FONT_STACK}">{source_note}</text>
</svg>"""


def main():
    data = load_dataset()
    configs = [
        ("en", False, "python-ollama-inference-benchmarks.svg"),
        ("en", True, "python-ollama-inference-benchmarks-mobile.svg"),
        ("es", False, "python-ollama-inference-benchmarks.es.svg"),
        ("es", True, "python-ollama-inference-benchmarks-mobile.es.svg"),
    ]

    for lang, mobile, filename in configs:
        svg_content = render_svg(data, lang=lang, mobile=mobile)

        # Write to companion local dir
        companion_path = os.path.join(COMPANION_DIR, filename)
        with open(companion_path, "w", encoding="utf-8") as f:
            f.write(svg_content)
        print(f"Wrote companion: {companion_path}")

        # Write to web repo public/assets/images/
        web_path = os.path.join(WEB_ASSETS_DIR, filename)
        with open(web_path, "w", encoding="utf-8") as f:
            f.write(svg_content)
        print(f"Wrote web repo:  {web_path}")


if __name__ == "__main__":
    main()
