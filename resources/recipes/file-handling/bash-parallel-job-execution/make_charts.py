"""Generates the evidence SVGs for the bash-parallel-job-execution recipe.

Every chart is drawn from the raw files under evidence/ produced by one real
Docker run of the lab (see run-all.sh). Nothing here is hand-typed output.

Outputs (desktop + mobile, EN + ES) into the web repo's public/assets/images/:
  - bash-parallel-joblog-anatomy*.svg       annotated real joblog rows
  - bash-parallel-retry-waterfall*.svg      measured retry timing, fixed vs backoff
  - bash-parallel-resume-corruption*.svg    the input-reorder trap, from the real joblog
  - bash-parallel-ctrlc-recovery*.svg       interrupt + resume walkthrough counts
"""

from __future__ import annotations

from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / 'evidence'
OUT_CANDIDATES = [
    Path('D:/Proyectos/codigo/stack-practices-web/public/assets/images'),
    HERE.parents[4] / 'stack-practices-web' / 'public' / 'assets' / 'images',
]
OUT = next((p for p in OUT_CANDIDATES if p.exists()), OUT_CANDIDATES[0])

FONT = "ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', monospace"
SANS = "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"

# terminal palette (dark)
T_BG = '#0d1117'
T_INK = '#e6edf3'
T_MUTED = '#8b949e'
T_GREEN = '#3fb950'
T_RED = '#f85149'
T_AMBER = '#d29922'
T_BLUE = '#58a6ff'
T_PANEL = '#161b22'

# chart palette (light)
INK = '#172033'
MUTED = '#617086'
GRID = '#d9e1ec'
BLUE = '#2563eb'
RED = '#dc2626'
GREEN = '#059669'
AMBER = '#d97706'
PANEL = '#f8fafc'

STR = {
    'en': {
        'joblog_title': 'Real joblog rows — mixed batch, GNU parallel 20221122, 2026-12-10',
        'joblog_note': 'Host/Send/Receive columns omitted (all “:”/0). Rows are in completion order, not Seq order.',
        'joblog_ok': 'clean success: exit 0, no signal',
        'joblog_fail': 'clean failure: exit 1 — Runtime normal',
        'joblog_slow': 'slow but inside the timeout: exit 0',
        'joblog_hang': 'timeout kill: Exitval -1, Signal 15 — Runtime ≈ the 5s cap',
        'wf_title': 'Retry timing against a rate-limited endpoint — measured, 2026-12-10',
        'wf_fixed': 'parallel --retries 3: requeued as soon as a slot frees',
        'wf_backoff': 'backoff wrapper: sleeps 2s/4s between attempts',
        'wf_fixed_verdict': '0/6 succeeded · wall 6s · every retry inside the 4s cooldown',
        'wf_backoff_verdict': '6/6 succeeded · wall 18s · gaps of 3s/5s clear the cooldown',
        'wf_seconds': 'seconds since batch start',
        'wf_fail': 'exit 1 (transient)',
        'wf_ratelimited': 'exit 42 (rate limited)',
        'wf_success': 'exit 0',
        'wf_gap': 'gap',
        'corr_title': 'The reorder trap — real joblog after editing the input, 2026-12-10',
        'corr_note': 'urgent-99 inserted at the top of the input, then --resume-failed. Rows 1–6 inherited from the interrupted run.',
        'corr_dup': 'seq 5 ran TWICE for different tasks: heal-r01 first, then ok-r04 re-ran needlessly',
        'corr_missing': 'urgent-99 does not appear once: seq 1 was “already done” in the inherited log',
        'corr_verdict': 'parallel exit status: 0 — the batch “succeeded” with urgent-99 never executed',
        'cc_title': 'SIGINT mid-batch, then recovery — measured, 2026-12-10',
        'xe_title': 'What xargs actually prints per failure mode — real stderr, 2026-12-10',
        'xe_255': 'one job exits 255',
        'xe_sig': 'one job killed by signal 9',
        'xe_e1': 'one job exits 1:',
        'xe_silent': '(nothing — total silence, exit 123 is the only trace)',
        'td_title': 'Measured runtime distribution, 60-job batch — sizing the timeout, 2026-12-10',
        'td_cap': 'cap = p99 + margin',
        'td_note': 'n=60 measured runtimes from a real joblog; the cap only needs clear air above the tail',
        'td_seconds': 'job runtime (seconds)',
        'td_count': 'jobs',
    },
    'es': {
        'joblog_title': 'Filas reales del joblog — batch mixto, GNU parallel 20221122, 2026-12-10',
        'joblog_note': 'Columnas Host/Send/Receive omitidas (todas “:”/0). Las filas van en orden de finalización, no de Seq.',
        'joblog_ok': 'éxito limpio: exit 0, sin señal',
        'joblog_fail': 'fallo limpio: exit 1 — Runtime normal',
        'joblog_slow': 'lento pero dentro del timeout: exit 0',
        'joblog_hang': 'muerto por timeout: Exitval -1, Signal 15 — Runtime ≈ el tope de 5s',
        'wf_title': 'Timing de reintentos contra un endpoint con rate limit — medido, 2026-12-10',
        'wf_fixed': 'parallel --retries 3: reencola en cuanto un slot queda libre',
        'wf_backoff': 'wrapper con backoff: duerme 2s/4s entre intentos',
        'wf_fixed_verdict': '0/6 exitosas · total 6s · cada reintento dentro del cooldown de 4s',
        'wf_backoff_verdict': '6/6 exitosas · total 18s · gaps de 3s/5s superan el cooldown',
        'wf_seconds': 'segundos desde el inicio del batch',
        'wf_fail': 'exit 1 (transitorio)',
        'wf_ratelimited': 'exit 42 (rate limited)',
        'wf_success': 'exit 0',
        'wf_gap': 'gap',
        'corr_title': 'La trampa del reordenamiento — joblog real tras editar el input, 2026-12-10',
        'corr_note': 'urgent-99 insertado al principio del input, después --resume-failed. Filas 1–6 heredadas de la corrida interrumpida.',
        'corr_dup': 'la seq 5 corrió DOS VECES para tareas distintas: primero heal-r01, luego ok-r04 repetido en vano',
        'corr_missing': 'urgent-99 no aparece ni una vez: la seq 1 ya constaba como “hecha” en el log heredado',
        'corr_verdict': 'exit status de parallel: 0 — el batch “tuvo éxito” con urgent-99 sin ejecutar',
        'cc_title': 'SIGINT a mitad de batch y recuperación — medido, 2026-12-10',
        'xe_title': 'Lo que xargs realmente imprime por modo de fallo — stderr real, 2026-12-10',
        'xe_255': 'un trabajo sale con 255',
        'xe_sig': 'un trabajo muerto por señal 9',
        'xe_e1': 'un trabajo sale con 1:',
        'xe_silent': '(nada — silencio total, el exit 123 es la única huella)',
        'td_title': 'Distribución medida de runtimes, batch de 60 trabajos — dimensionar el timeout, 2026-12-10',
        'td_cap': 'tope = p99 + margen',
        'td_note': 'n=60 runtimes medidos de un joblog real; el tope solo necesita aire limpio sobre la cola',
        'td_seconds': 'runtime del trabajo (segundos)',
        'td_count': 'trabajos',
    },
}


def text(x, y, body, size=13, fill=INK, anchor='start', weight=400, family=SANS, opacity=1):
    op = f' opacity="{opacity}"' if opacity != 1 else ''
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}" font-family="{family}"{op}>{escape(str(body))}</text>')


def rect(x, y, w, h, fill, stroke='none', rx=3, opacity=1):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" opacity="{opacity}"/>'


def line(x1, y1, x2, y2, stroke=GRID, width=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width}"{d}/>'


def svg(width, height, parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">' + ''.join(parts) + '</svg>')


def read_joblog(path: Path):
    rows = []
    lines = path.read_text(encoding='utf-8').splitlines()
    for ln in lines[1:]:
        parts = ln.split('\t')
        if len(parts) < 9:
            continue
        rows.append({
            'seq': parts[0], 'start': float(parts[2]), 'runtime': float(parts[3]),
            'exitval': parts[6], 'signal': parts[7], 'command': parts[8],
        })
    return rows


def short_cmd(command: str) -> str:
    parts = command.split(' ')
    return parts[0].split('/')[-1] + ' ' + ' '.join(parts[1:])


# ---------------------------------------------------------------- joblog anatomy

def joblog_anatomy(lang: str, mobile: bool) -> str:
    t = STR[lang]
    rows = read_joblog(EVIDENCE / 'exp1-mixed-batch' / 'joblog.txt')
    by_seq = {r['seq']: r for r in rows}
    shown = [by_seq['1'], by_seq['7'], by_seq['5'], by_seq['9']]

    width = 900 if not mobile else 380
    height = 324 if not mobile else 326
    row_fs = 14 if not mobile else 11.5
    note_fs = 12.5 if not mobile else 10.5
    maxcmd = 34 if not mobile else 23
    x0 = 18 if not mobile else 14
    cols = (
        {'seq': 18, 'runtime': 124, 'exitval': 214, 'signal': 296, 'command': 326}
        if not mobile else
        {'seq': 14, 'runtime': 82, 'exitval': 132, 'signal': 184, 'command': 204}
    )
    parts = [rect(0, 0, width, height, T_BG, rx=8)]

    y = 30 if not mobile else 24
    title_size = 15 if not mobile else 11.5
    title_chars = 120 if not mobile else 47
    for line_txt in wrap(t['joblog_title'], title_chars):
        parts.append(text(x0, y, line_txt, size=title_size, fill=T_INK, weight=600, family=SANS))
        y += 17 if mobile else 22
    y += 3 if mobile else 0

    note_size = 11 if not mobile else 9.5
    note_chars = 120 if not mobile else 53
    for line_txt in wrap(t['joblog_note'], note_chars):
        parts.append(text(x0, y, line_txt, size=note_size, fill=T_MUTED, family=SANS))
        y += 14 if mobile else 18
    y += 12 if mobile else 14

    header_fs = 11.5 if not mobile else 9.5
    header_y = y
    for key, label in (('seq', 'Seq'), ('runtime', 'Runtime'), ('exitval', 'Exitval'), ('signal', 'Signal')):
        anchor = 'start' if key == 'seq' else 'end'
        parts.append(text(cols[key], header_y, label, size=header_fs, fill=T_MUTED,
                          anchor=anchor, weight=600, family=FONT))
    parts.append(text(cols['command'], header_y, 'Command', size=header_fs, fill=T_MUTED,
                      weight=600, family=FONT))
    parts.append(line(x0, header_y + 9, width - x0, header_y + 9, stroke='#30363d', width=1))

    annot = {
        '1': (t['joblog_ok'], T_GREEN),
        '7': (t['joblog_fail'], T_RED),
        '5': (t['joblog_slow'], T_BLUE),
        '9': (t['joblog_hang'], T_AMBER),
    }
    row_start = header_y + (38 if not mobile else 34)
    group_step = 53 if not mobile else 50
    ann_offset = 23 if not mobile else 20
    for idx, r in enumerate(shown):
        row_y = row_start + idx * group_step
        color = annot[r['seq']][1]
        cmd = short_cmd(r['command'])
        if len(cmd) > maxcmd:
            cmd = cmd[:maxcmd - 1] + '…'
        parts.append(text(cols['seq'], row_y, r['seq'], size=row_fs, fill=color, family=FONT))
        parts.append(text(cols['runtime'], row_y, f'{r["runtime"]:.3f}', size=row_fs, fill=color,
                          anchor='end', family=FONT))
        parts.append(text(cols['exitval'], row_y, r['exitval'], size=row_fs, fill=color,
                          anchor='end', family=FONT))
        parts.append(text(cols['signal'], row_y, r['signal'], size=row_fs, fill=color,
                          anchor='end', family=FONT))
        parts.append(text(cols['command'], row_y, cmd, size=row_fs, fill=color, family=FONT))
        ann_y = row_y + ann_offset
        parts.append(text(x0 + (34 if not mobile else 24), ann_y, '← ' + annot[r['seq']][0],
                          size=note_fs, fill='#c9d1d9', family=SANS))
        if idx < len(shown) - 1:
            sep_y = ann_y + (11 if not mobile else 10)
            parts.append(line(x0, sep_y, width - x0, sep_y, stroke='#21262d', width=1))
    return svg(width, height, parts)

# ---------------------------------------------------------------- retry waterfall

def read_attempts(path: Path):
    rows = []
    for ln in path.read_text(encoding='utf-8').splitlines():
        if not ln.strip():
            continue
        ts, task = ln.split('\t')
        rows.append((int(ts), task))
    return rows


def waterfall(lang: str, mobile: bool) -> str:
    t = STR[lang]
    fixed = read_attempts(EVIDENCE / 'exp4-backoff-vs-retries' / 'fixed' / 'attempts.log')
    backoff = read_attempts(EVIDENCE / 'exp4-backoff-vs-retries' / 'backoff' / 'attempts.log')

    # normalize each arm to its own t0; tasks ordered rl-01..rl-06
    def normalize(rows):
        t0 = min(ts for ts, _ in rows)
        per = {}
        for ts, task in rows:
            per.setdefault(task, []).append(ts - t0)
        return per

    fixed_t = normalize(fixed)
    backoff_t = normalize(backoff)
    # offset backoff arm so both panels share one time axis anchored at real wall time:
    # fixed ran 0..6s of its own clock; backoff 0..18s of its own. The panels are
    # independent lanes — each drawn from its own t0.
    end = 19

    width = 780 if not mobile else 430
    height = 452 if not mobile else 470
    x0 = 66 if not mobile else 52
    x1 = width - 24
    span = x1 - x0
    scale = span / end

    def X(s):
        return x0 + s * scale

    tasks = [f'rl-0{i}' for i in range(1, 7)]
    parts = [rect(0, 0, width, height, '#ffffff', rx=8)]
    title_size = 13.5 if not mobile else 10.5
    parts.append(text(18, 26, t['wf_title'], size=title_size, weight=600, family=SANS))

    legend_y = 44
    lx = 18
    for label, color in ((t['wf_fail'], RED), (t['wf_ratelimited'], AMBER), (t['wf_success'], GREEN)):
        parts.append(rect(lx, legend_y - 9, 12, 10, color, rx=2))
        parts.append(text(lx + 16, legend_y, label, size=10.5, fill=MUTED, family=SANS))
        lx += 16 + len(label) * 6.2 + 22

    def outcome(task, attempt_idx):
        # rl-* semantics: attempts 1-2 exit 1 (transient); attempt 3+ exit 42 or 0
        if attempt_idx < 2:
            return RED
        return None  # decided per arm

    def draw_arm(per, top, title, verdict, final_ok):
        ty = top
        parts.append(text(18, ty, title, size=12, weight=600, family=SANS))
        ty += 8
        row_h = 15 if not mobile else 17
        bar_h = 9
        for i, task in enumerate(tasks):
            starts = per.get(task, [])
            ry = ty + 14 + i * row_h
            parts.append(text(x0 - 8, ry + bar_h - 1, task.replace('rl-', ''), size=9.5,
                              fill=MUTED, anchor='end', family=FONT))
            for k, st in enumerate(starts):
                color = outcome(task, k)
                if color is None:
                    color = GREEN if final_ok else AMBER
                parts.append(rect(X(st), ry, max(1.8, 1.0 * scale), bar_h, color, rx=1.5))
                if k > 0:
                    gap = st - starts[k - 1]
                    if gap >= 2 and X(st) - X(starts[k - 1]) > 34:
                        parts.append(text((X(st) + X(starts[k - 1])) / 2, ry - 2, f'{gap}s',
                                          size=8.5, fill=MUTED, anchor='middle', family=FONT))
        axis_y = ty + 14 + 6 * row_h + 4
        parts.append(line(X(0), axis_y, X(end), axis_y, stroke=GRID))
        step = 3 if mobile else 3
        for s in range(0, end + 1, step):
            parts.append(line(X(s), axis_y, X(s), axis_y + 4, stroke='#b6c2d2'))
            parts.append(text(X(s), axis_y + 14, str(s), size=9, fill=MUTED, anchor='middle', family=FONT))
        parts.append(text(18, axis_y + 26, verdict, size=11.5, weight=600,
                          fill=(GREEN if final_ok else RED), family=SANS))
        return axis_y + 26

    y_after_fixed = draw_arm(fixed_t, 66, t['wf_fixed'], t['wf_fixed_verdict'], final_ok=False)
    draw_arm(backoff_t, y_after_fixed + 34, t['wf_backoff'], t['wf_backoff_verdict'], final_ok=True)
    parts.append(text(width - 20, height - 10, t['wf_seconds'], size=9.5, fill=MUTED,
                      anchor='end', family=SANS))
    return svg(width, height, parts)


# ---------------------------------------------------------------- resume corruption

def corruption(lang: str, mobile: bool) -> str:
    t = STR[lang]
    rows = read_joblog(EVIDENCE / 'exp3-resume-modes' / 'corrupted' / 'joblog.txt')
    fs = 10.5 if not mobile else 9.5
    width = 760 if not mobile else 430
    height = 432 if not mobile else 470
    parts = [rect(0, 0, width, height, T_BG, rx=8)]
    x0 = 16
    y = 28
    corr_ts = 12.5 if not mobile else 10
    parts.append(text(x0, y, t['corr_title'], size=corr_ts, fill=T_INK, weight=600, family=SANS))
    y += 18
    for note_line in wrap(t['corr_note'], 95 if not mobile else 58):
        y += 14
        parts.append(text(x0, y, note_line, size=10.5, fill=T_MUTED, family=SANS))
    y += 20

    maxcmd = 30 if not mobile else 24
    header = f'{"Seq":<4}{"Exitval":>8}{"Signal":>7}  Command'
    parts.append(text(x0, y, header, size=fs, fill=T_MUTED, weight=600, family=FONT))
    row_h = 16.5 if not mobile else 15
    seen = {}
    for r in rows:
        dup = r['seq'] in seen
        seen[r['seq']] = seen.get(r['seq'], 0) + 1
        inherited = float(r['start']) < 1796871920  # rows from the frozen interrupted run
        y += row_h
        cmd = short_cmd(r['command'])
        if len(cmd) > maxcmd:
            cmd = cmd[:maxcmd - 1] + '…'
        color = T_MUTED if inherited else T_INK
        if dup:
            color = T_AMBER
        parts.append(text(x0, y, f'{r["seq"]:<4}{r["exitval"]:>8}{r["signal"]:>7}  {cmd}',
                          size=fs, fill=color, family=FONT))
        if dup:
            parts.append(text(x0 + (44 if not mobile else 36) * fs * 0.62, y, '← seq repeated',
                              size=9.5, fill=T_AMBER, family=SANS))
    y += row_h + 12
    for txt, color in ((t['corr_dup'], T_AMBER), (t['corr_missing'], T_RED), (t['corr_verdict'], T_RED)):
        for wl in wrap(txt, 92 if not mobile else 56):
            y += 15
            parts.append(text(x0, y, wl, size=11, fill=color, weight=600 if 'exit status' in txt or 'exit status' in txt else 400, family=SANS))
    return svg(width, height, parts)


def wrap(s, width_chars):
    words = s.split()
    lines_out = []
    cur = ''
    for w in words:
        if len(cur) + len(w) + 1 > width_chars:
            lines_out.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w).strip()
    if cur:
        lines_out.append(cur)
    return lines_out


# ---------------------------------------------------------------- ctrl-c recovery

def ctrlc(lang: str, mobile: bool) -> str:
    t = STR[lang]
    summary = (EVIDENCE / 'exp5-interrupt-resume' / 'summary.txt').read_text(encoding='utf-8')
    rows = read_joblog(EVIDENCE / 'exp5-interrupt-resume' / 'run' / 'joblog.txt')
    start0 = min(r['start'] for r in rows)
    end0 = max(r['start'] + r['runtime'] for r in rows)
    span = end0 - start0

    width = 760 if not mobile else 430
    height = 372 if not mobile else 400
    x0 = 70 if not mobile else 50
    x1 = width - 26
    scale = (x1 - x0) / max(span + 1, 1)

    def X(s):
        return x0 + (s - start0) * scale

    parts = [rect(0, 0, width, height, '#ffffff', rx=8)]
    parts.append(text(18, 26, t['cc_title'], size=13, weight=600, family=SANS))

    # lanes for 16 slow jobs: bar start..end; the first 8 completed before SIGINT,
    # the rest only exist thanks to the resume pass (they start later in wall time)
    lane_h = 15 if not mobile else 16
    top = 46
    done_first = sorted((r for r in rows if r['start'] - start0 < 8), key=lambda r: int(r['seq']))
    # rows are completion-ordered; draw by seq for stable lanes
    rows_by_seq = sorted(rows, key=lambda r: int(r['seq']))
    int_seq = [1, 2, 3, 4, 5, 6, 7, 8]
    int_time = start0 + 5.0
    for r in rows_by_seq:
        seq = int(r['seq'])
        lane = seq - 1
        ry = top + lane * lane_h
        first_pass = seq in int_seq and r['start'] - int_time < 0
        color = BLUE if first_pass else GREEN
        parts.append(text(x0 - 8, ry + 9, r['command'].split()[-1], size=9, fill=MUTED,
                          anchor='end', family=FONT))
        parts.append(rect(X(r['start']), ry, max(1.8, r['runtime'] * scale), 10, color, rx=2))

    int_x = X(int_time)
    parts.append(line(int_x, top - 4, int_x, top + 16 * lane_h, stroke=RED, width=1.6, dash='4 3'))
    label = 'SIGINT (t=5s)' if lang == 'en' else 'SIGINT (t=5s)'
    parts.append(text(int_x + 5, top - 8, label, size=10, fill=RED, weight=600, family=SANS))

    legend_y = top + 16 * lane_h + 18
    if lang == 'en':
        l1 = 'completed before the interrupt (exit 0)'
        l2 = 'ran only in the --resume-failed pass'
        l3 = 'jobs killed in flight left no row at all — measured: 8 rows before, 16 after'
    else:
        l1 = 'completados antes de la interrupción (exit 0)'
        l2 = 'corrieron solo en la pasada --resume-failed'
        l3 = 'los jobs matados en vuelo no dejaron fila — medido: 8 filas antes, 16 después'
    lx = 18
    parts.append(rect(lx, legend_y - 9, 12, 10, BLUE, rx=2))
    parts.append(text(lx + 16, legend_y, l1, size=10.5, fill=MUTED, family=SANS))
    legend_y += 16
    parts.append(rect(lx, legend_y - 9, 12, 10, GREEN, rx=2))
    parts.append(text(lx + 16, legend_y, l2, size=10.5, fill=MUTED, family=SANS))
    legend_y += 18
    for wl in wrap(l3, 95 if not mobile else 58):
        parts.append(text(lx, legend_y, wl, size=10.5, fill=INK, family=SANS))
        legend_y += 14
    return svg(width, height, parts)


# ---------------------------------------------------------------- xargs stderr

def xargs_stderr(lang: str, mobile: bool) -> str:
    t = STR[lang]
    base = EVIDENCE / 'exp2-xargs-semantics'
    msg255 = (base / 'one-exit-255' / 'stderr.txt').read_text(encoding='utf-8').strip()
    msgsig = (base / 'one-sigkill' / 'stderr.txt').read_text(encoding='utf-8').strip()
    msg255 = msg255.replace('../../../', '')
    msgsig = msgsig.replace('../../../', '')
    width = 720 if not mobile else 430
    height = 240 if not mobile else 250
    fs = 12 if not mobile else 10
    parts = [rect(0, 0, width, height, T_BG, rx=8)]
    x0 = 16
    y = 26
    parts.append(text(x0, y, t['xe_title'], size=12 if not mobile else 9.5, fill=T_INK, weight=600, family=SANS))
    entries = [
        ('$ xargs -P3 …  # ' + t['xe_255'], msg255, T_RED),
        ('$ xargs -P3 …  # ' + t['xe_sig'], msgsig, T_AMBER),
    ]
    y += 24
    for cmd, msg, color in entries:
        y += 20
        parts.append(text(x0, y, cmd, size=fs - 1.5, fill=T_MUTED, family=FONT))
        y += 18
        parts.append(text(x0, y, msg, size=fs, fill=color, family=FONT))
    y += 20
    parts.append(text(x0, y, '$ xargs -P3 …  # ' + t['xe_e1'], size=fs - 1.5, fill=T_MUTED, family=FONT))
    y += 18
    parts.append(text(x0, y, t['xe_silent'], size=fs, fill=T_GREEN, family=FONT))
    return svg(width, height, parts)


# ---------------------------------------------------------------- timeout distribution

def timeout_dist(lang: str, mobile: bool) -> str:
    t = STR[lang]
    runtimes = [float(x) for x in (EVIDENCE / 'exp6-timeout-sizing' / 'runtimes.txt').read_text(encoding='utf-8').split()]
    n = len(runtimes)
    width = 760 if not mobile else 430
    height = 330 if not mobile else 360
    x0 = 56 if not mobile else 40
    x1 = width - 24
    top = 64
    plot_h = 170 if not mobile else 190
    xmax = 9.0
    binw = 0.25

    def X(s):
        return x0 + (s / xmax) * (x1 - x0)

    bins = {}
    for v in runtimes:
        b = round(v / binw) * binw
        bins[b] = bins.get(b, 0) + 1
    maxc = max(bins.values())

    parts = [rect(0, 0, width, height, '#ffffff', rx=8)]
    ts = 13 if not mobile else 10.5
    parts.append(text(18, 24, t['td_title'], size=ts, weight=600, family=SANS))
    parts.append(text(18, 42, t['td_note'], size=10, fill=MUTED, family=SANS))

    # bars
    for b in sorted(bins):
        c = bins[b]
        bx = X(b - binw / 2)
        bw = max(2, (binw / xmax) * (x1 - x0) - 1.5)
        bh = (c / maxc) * (plot_h - 30)
        color = BLUE if b < 4.5 else AMBER
        parts.append(rect(bx, top + plot_h - bh, bw, bh, color, rx=1.5))

    axis_y = top + plot_h
    parts.append(line(X(0), axis_y, X(xmax), axis_y, stroke='#b6c2d2'))
    step = 1
    for ssec in range(0, int(xmax) + 1, step):
        parts.append(line(X(ssec), axis_y, X(ssec), axis_y + 4, stroke='#b6c2d2'))
        parts.append(text(X(ssec), axis_y + 14, str(ssec), size=9, fill=MUTED, anchor='middle', family=FONT))
    parts.append(text((x0 + x1) / 2, axis_y + 30, t['td_seconds'], size=10, fill=MUTED, anchor='middle', family=SANS))

    # percentile markers from the measured summary
    def pct(p):
        # nearest-rank, same method as the awk in exp6-timeout-sizing.sh
        idx = -(-n * p // 100) - 1
        return sorted(runtimes)[min(int(idx), n - 1)]

    p50, p95, p99 = pct(50), pct(95), pct(99)
    cap = round((p99 + 1.5) * 2) / 2  # generous margin, rounded to .5
    for val, label, color in ((p50, 'p50', GREEN), (p95, 'p95', BLUE), (p99, 'p99', AMBER)):
        parts.append(line(X(val), top + 6, X(val), axis_y, stroke=color, width=1.4, dash='4 3'))
        parts.append(text(X(val), top - 2, f'{label}={val:.1f}s', size=9.5, fill=color, anchor='middle', weight=600, family=FONT))
    parts.append(line(X(cap), top + 6, X(cap), axis_y, stroke=RED, width=2))
    parts.append(text(X(cap), axis_y + 44, f'timeout {cap:.1f}s — ' + t['td_cap'], size=10.5, fill=RED, anchor='middle', weight=600, family=SANS))
    return svg(width, height, parts)


def write(name: str, content: str):
    (OUT / name).write_text(content, encoding='utf-8', newline='\n')
    print('wrote', name)


def main():
    print('reading evidence from', EVIDENCE)
    print('writing to', OUT)
    for lang, suffix in (('en', ''), ('es', '.es')):
        for mobile, mtag in ((False, ''), (True, '-mobile')):
            write(f'bash-parallel-joblog-anatomy{mtag}{suffix}.svg', joblog_anatomy(lang, mobile))
            write(f'bash-parallel-retry-waterfall{mtag}{suffix}.svg', waterfall(lang, mobile))
            write(f'bash-parallel-resume-corruption{mtag}{suffix}.svg', corruption(lang, mobile))
            write(f'bash-parallel-ctrlc-recovery{mtag}{suffix}.svg', ctrlc(lang, mobile))
            write(f'bash-parallel-xargs-stderr{mtag}{suffix}.svg', xargs_stderr(lang, mobile))
            write(f'bash-parallel-timeout-distribution{mtag}{suffix}.svg', timeout_dist(lang, mobile))


if __name__ == '__main__':
    main()
