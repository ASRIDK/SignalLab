"""Build a self-contained offline report. No JavaScript libraries or remote assets."""
import json

STYLE = """
*{box-sizing:border-box}body{margin:0;color:#192425;background:#f8f7f2;font:17px/1.58 system-ui,sans-serif}
main{width:min(1010px,91vw);margin:auto}header,footer,.row{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px}
header{padding:24px 0 16px;border-bottom:1px solid #bec5c1}header,footer,label,.tag,.legend,th,caption{font:600 12px/1.55 ui-monospace,Menlo,monospace;letter-spacing:.015em}
header b{font-size:15px;display:inline-flex;gap:10px;align-items:center}header svg{background:var(--ink);border-radius:50%;padding:5px}
h1,h2,h3,p{margin:0}h1,h2{font-family:Georgia,serif;font-weight:normal;line-height:1.04;letter-spacing:-.043em;text-wrap:balance}
h1{font-size:clamp(43px,6.1vw,76px);margin:38px 0 17px}h2{font-size:clamp(27px,4vw,39px);margin:7px 0 14px}h3{font-size:18px;margin:0 0 8px}
p{max-width:76ch}p+p{margin-top:12px}.lead{font-size:clamp(17px,2.4vw,22px);max-width:70ch;margin:0 0 30px;color:#364848}
figure{margin:0;background:#fff;border:1px solid #c9d0cc;padding:clamp(13px,3vw,26px);border-radius:12px;box-shadow:0 5px 15px #21323408}
.legend{display:flex;flex-wrap:wrap;gap:7px 18px;font-weight:500;align-items:center}.legend b{display:inline-flex;align-items:center;gap:6px}
.chart{width:100%;height:auto;display:block;margin:8px 0 5px}.plots{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px;margin-top:18px}
label{color:var(--ink);font-size:13px;display:flex;align-items:center;gap:16px;margin:12px 0;flex-wrap:wrap}
input[type=range]{accent-color:var(--ink);min-width:120px;flex:1;margin:0;cursor:ew-resize;height:26px}
output{font-variant-numeric:tabular-nums}figcaption,.muted,footer{font-size:14px;color:#4b5a5a}figcaption{padding-top:12px;border-top:1px solid #e0e5e3}
section{padding:36px 0;border-bottom:1px solid #c4ccc7}.tag,a,strong{color:var(--ink)}.tag{letter-spacing:.09em;text-transform:uppercase}
table{width:100%;font-size:15px;font-variant-numeric:tabular-nums;border-collapse:collapse;white-space:nowrap;margin:18px 0 10px}
th,td{text-align:right;padding:10px;border-bottom:1px solid #d6dcda}th:first-child,td:first-child{text-align:left}th{color:#485653}
tbody tr.focus{background:var(--wash);color:var(--ink);font-weight:600}.scroll{overflow-x:auto;max-width:100%}.scroll:focus-visible,input:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.gap{font:bold 20px/1.4 Georgia,serif;color:var(--ink);margin:12px 0 0}.read{font:13px/1.5 ui-monospace,Menlo,monospace;color:#344a4c}
aside{padding:18px 22px;background:var(--wash);margin:24px 0 0;border-left:3px solid var(--ink)}a{text-underline-offset:3px}footer{padding:24px 0 40px;font-weight:500;font-size:12px}
#timing figure{margin-top:20px}#timing fieldset{margin:0 0 12px;border:0;padding:0;min-width:0}
#timing legend{font-weight:600;margin-bottom:8px;padding:0}
.feeds{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.feeds label{cursor:pointer;gap:7px;flex-wrap:nowrap;margin:0;padding:10px 8px;border:1px solid #bec5c1;border-radius:6px}
.feeds input{margin:0;accent-color:var(--ink)}.feeds label:has(:checked){background:var(--wash);border-color:var(--ink)}
#timing .gap{margin-bottom:4px}#timing figcaption{margin-top:12px}
@media(max-width:650px){.feeds{grid-template-columns:repeat(2,1fr)}.feeds label{font-size:12px}}
@media(max-width:650px){body{font-size:16px}.plots{grid-template-columns:1fr;gap:12px}th,td{padding:7px;font-size:12px}section{padding:27px 0}header{font-size:11px}h1{margin-top:26px}label{gap:10px}.legend{font-size:11px}.read{font-size:12px}}
@media print{body{background:white;color:black;font-size:12pt}header,footer{padding:8px 0}figure,table,aside{break-inside:avoid}.scroll{overflow:visible}input{display:none}h1{font-size:35pt}h2{font-size:22pt}}
"""

def heading(title, ident, accent, wash, mark):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Signal Lab</title><style>:root{{--ink:{accent};--wash:{wash}}}{STYLE}</style></head>
<body><main><header><b><svg width="35" height="35" viewBox="0 0 30 30" aria-hidden="true"><path d="{mark}" fill="none" stroke="white" stroke-width="2.4"/></svg> Signal Lab</b>
<span>{ident} &nbsp; / &nbsp; Simulated study</span></header>"""


def table(headers, rows, highlight=None):
    text = '<div class="scroll" tabindex="0" role="region" aria-label="Results table, scroll for more columns"><table><thead><tr>'
    text += "".join(f'<th scope="col">{h}</th>' for h in headers)+'</tr></thead><tbody>'
    for row in rows:
        css = ' class="focus"' if row[0]==highlight else ''
        text += f'<tr{css}><td>{row[0]}</td>' + "".join(f"<td>{value}</td>" for value in row[1:]) + "</tr>"
    return text + "</tbody></table></div>"


def key(items):
    return '<div class="legend">' + ''.join(
        f'<b><svg width="19" height="9" aria-hidden="true"><path d="M0 5h19" stroke="{color}" stroke-width="3" stroke-dasharray="{dash}"/></svg>{label}</b>'
        for label,color,dash in items) + '</div>'


def chart(series, labels, low, high, ticks, name, cursor, chosen, width=444, height=222, bands=None):
    n = len(next(iter(series.values())))
    x = lambda i: 36 + i*(width-48)/(n-1)
    y = lambda p: 12 + (high-p)*(height-42)/(high-low)
    chunks = [f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{name}">']
    if bands:
        for i,v in enumerate(bands):
            if v:
                chunks.append(f'<rect fill="#efe9fa" x="{x(i-.5):.2f}" y="12" width="{(width-48)/(n-1)+.2:.2f}" height="{height-42}"/>')
    for v in ticks:
        chunks.append(f'<path d="M36 {y(v)}H{width-12}" stroke="#d8dfdf"/><text x="30" y="{y(v)+4}" font-size="13" fill="#435354" text-anchor="end">{v:g}</text>')
    for i in [0,n//4,n//2,n*3//4,n-1]:
        chunks.append(f'<text x="{x(i)}" y="{height-7}" text-anchor="{"end" if i==n-1 else "middle"}" fill="#435354" font-size="13">{i}</text>')
    for label, color, dash in labels:
        points = " ".join(f"{x(i):.2f},{y(p):.2f}" for i,p in enumerate(series[label]))
        chunks.append(f'<polyline points="{points}" stroke="{color}" stroke-width="2.2" stroke-linejoin="round" stroke-dasharray="{dash}" fill="none"/>')
    chunks.append(f'<path id="{cursor}" d="M0 10V{height-28}" stroke="#1b2225" stroke-width="1.5" transform="translate({x(chosen):.2f} 0)"/></svg>')
    return "".join(chunks)


def summary_row(data, names):
    return [[case] + [f'{v["scores"][m][names[0]]:.4f}' for m in names[1:]]
            + [f'{v["diff"][1]:+.4f} to {v["diff"][2]:+.4f}']
            for case,v in data["cases"].items()]


def timing_section(clocks):
    """Render the measured alternatives up front so the report works offline."""
    first, last = clocks["seeds"]
    paths = last - first + 1
    controls, panels = [], []
    for name, case in clocks["cases"].items():
        scores, counts = case["scores"], case["counts"]
        pair = case["paired_mae"]["Confirm - EMA"]
        active = name == "Combined"
        controls.append(f'<label><input type="radio" name="feed" value="{name}" '
                        f'aria-controls="feed-{name}"{" checked" if active else ""}>{name}</label>')
        rows = []
        for policy, method in (("repeat", "Confirm"), ("latest", "Confirm"),
                               ("update", "Confirm"), ("update", "EMA")):
            s = scores[policy][method]
            rows.append([f"{method} · {policy}"] + [f"{s[k]:.4f}" for k in ("mae", "rmse", "jump")])
        before = scores["repeat"]["Kalman"]["mae"]
        after = scores["update"]["Kalman"]["mae"]
        direction = "rose" if after > before else "fell"
        change = (f"{direction} from {before:.4f} to {after:.4f}" if after != before
                  else f"stayed at {after:.4f}")
        full = scores["update"]
        repeats = scores["repeat"]["Confirm"]["mae"]
        latest = scores["latest"]["Confirm"]["mae"]
        diagnosis = ""
        if active:
            diagnosis = (f"<p>Holding through silence alone changed Confirm MAE by "
                         f"{latest-repeats:+.5f}. Keeping the other fresh quotes in each batch "
                         f"then changed it by {full['Confirm']['mae']-latest:+.5f}. "
                         "The gain came from processing the full batches.</p>")
        cost = ("EMA had lower RMSE and smaller errors at jumps. "
                if all(full["EMA"][k] < full["Confirm"][k] for k in ("rmse", "jump")) else "")
        panels.append(f"""
<div id="feed-{name}"{"" if active else " hidden"}>
<p class="muted">{name} · {counts["silent"]:,} of {counts["sources"]:,} ticks without fresh quotes, including warm-up. Batches contained {counts["burst_extra"]:,} extra fresh quotes.</p>
<h3 class="gap">Confirm had lower MAE than EMA on {pair["wins"]} of {paths} paths.</h3>
<p class="muted">Using every fresh quote, Confirm − EMA averaged {pair["mean"]:+.5f} points. The paired 95% bootstrap interval was {pair["lower"]:+.5f} to {pair["upper"]:+.5f}.</p>
{table(["Method · policy", "MAE", "RMSE", "Jump error"], rows, "Confirm · update")}
<p>{cost}Moving from repeat to update, Kalman MAE {change}.</p>
{diagnosis}
</div>""")
    return f"""
<section id="timing" aria-labelledby="timing-title">
<span class="tag">04 · Irregular arrivals</span><h2 id="timing-title">Does silence count as a second quote?</h2>
<p>Suppose the price reads 50, then 51.40, then nothing arrives. Feeding in 51.40 again would confirm the jump. Holding the estimate at 50 leaves the decision open until another quote arrives.</p>
<p>Source time marks when a quote was made. Arrival time marks when the filter can use it. After the opening quote, dropouts omit each quote with probability 25% and jitter adds a delay of 0–3 ticks. Combined does both. Every tick after warm-up counts, even when nothing arrives.</p>
<figure>
<fieldset hidden><legend>Choose a feed</legend><div class="feeds">{"".join(controls)}</div></fieldset>
<p class="muted"><strong>Repeat</strong> takes the newest quote in a batch and feeds it in again on silent ticks. <strong>Latest</strong> takes the same quote but holds the estimate through silence. <strong>Update</strong> also holds, and uses every fresh quote in source order.</p>
<div aria-live="polite">{"".join(panels)}</div>
<figcaption>Fresh sources must be newer than the last one accepted. Seeds {first}–{last} use the original settings. Lower errors are better. Jump error is measured at the actual shift, even if the quote arrives later. <a href="timing.json">Timing results</a></figcaption>
</figure></section>"""


def render(data, example, clocks):
    scores = data["cases"]["Main"]["scores"]
    main = table(["Method", "MAE ↓", "RMSE ↓", "Spike error", "Jump error", "Ticks to recover"],
                 [[m]+[f'{s[k]:.3f}' for k in ("mae","rmse","spike","jump","ticks")]
                  for m,s in scores.items()], "Confirm")
    stress = table(["Condition","EMA","Kalman","Confirm","95% interval · Confirm − EMA"],
                   summary_row(data, ["mae","EMA","Kalman","Confirm"]))
    title = "A bad quote or a real jump?"
    start = heading(title,"01 &nbsp; / &nbsp; Price estimation","#06645c","#e3f2ee","M2 19h8l4-14 3 19 3-10h8")
    keys = [("Quote","#9c5730","none"),("truth","#293742","5 4"),("EMA","#7760ac","2 3"),("Confirm","#007367","none")]
    panels = ""
    for i, (name,series) in enumerate(example.items()):
        plot = chart(series,keys,49.5,52,[50,51,52],name+" and causal estimates, in price points",f"c{i}",16)
        panels += f'<div><h3>{name}</h3>{plot}<output class="read" id="read{i}"></output></div>'
    diff = 100*(1-scores["Confirm"]["mae"]/scores["EMA"]["mae"])
    return start+f"""
<h1>{title}</h1>
<p class="lead">Two quotes rise by exactly the same amount. One falls back. The other stays up. What can we tell at the first tick?</p>
<figure><div class="row"><b>Two futures, one history</b>{key(keys)}</div>
<div class="plots">{panels}</div>
<label>Inspect tick <output id="time">16</output><input id="tick" type="range" min="0" max="39" step="1" value="16" aria-label="Inspect both example charts at a tick"></label>
<figcaption>Move from tick 16 to 17. The dark dashed line is the hidden price. All filters use only the orange observations up to the cursor. The full path is visible here for comparison. These two examples illustrate the idea and do not enter the test scores.</figcaption></figure>
<section><span class="tag">01 · What changes the answer</span><h2>What changes on the second tick?</h2>
<p>A moving average gives the latest quote a weight of {data["alpha"]:.0%}. A scalar Kalman filter changes its weight according to how unsure it is. Our confirmation rule uses the same gain schedule as Kalman for small moves. At a gap of {data["threshold"]:.2f} points it waits. If the next quote supports the move, it averages the pair.</p>
<p>The simulator gives us a hidden price at every tick. Each method estimates that price <em>now</em>. The two paths above share every observation through tick 16. No causal method can distinguish them there.</p>
</section>
<section><span class="tag">02 · Held-out results</span><h2>{diff:.1f}% lower average error than the EMA.</h2>
<p>Each of 40 simulated paths contributes 810 scored ticks after warm-up. All errors are in price points. MAE averages absolute misses. RMSE gives larger misses more weight.</p>
{main}
<p class="muted">Spike and jump errors use the first tick of each event. Recovery counts ticks until error is at most a quarter of the jump size. A miss after eight observations counts as eight. Averages give each path equal weight.</p>
<aside><h3>The cost of waiting</h3><p>Confirmation has the largest error when a real jump first arrives. The EMA has lower RMSE. The raw quote responds fastest when a move is genuine, but follows bad quotes as well.</p></aside></section>
<section><span class="tag">03 · Stress test</span><h2>What happens if the feed is late?</h2>
<p>At a delay of three, the estimate at tick 100 sees quotes only through tick 97. The target stays at tick 100. We also try bad quotes that persist for two ticks and multiply ordinary quote noise by 1.8.</p>
{stress}
<p class="muted">MAE, lower is better. The last column resamples the 40 paired path differences 1,000 times. Negative values favor confirmation. It nearly loses its advantage when bad quotes repeat. Kalman edges ahead in the noisier feed.</p></section>
{timing_section(clocks)}
<section><span class="tag">05 · A separate reality check</span><h2>Two venues can disagree.</h2>
<p>In one optional local check, 83 accepted pairs from three public-market recordings formed 23 uninterrupted segments. We estimated the first venue’s price and compared it with the other venue’s midpoint for the same outcome, as known at the end of each snapshot.</p>
{table(["Cross-venue mean absolute gap","Quote","EMA","Kalman","Confirm"],[["0–100 scale","0.466","0.487","0.499","0.484"]])}
<p>The raw midpoint was closest. Neither venue provides ground truth. Quotes can arrive at different times, and the sessions are short. This descriptive comparison is separate from the simulations. Only these aggregates are included.</p></section>
<section><span class="tag">06 · Reproduce</span><h2>What the experiment leaves out</h2>
<p>The simulation uses a random walk with added jumps and measurement noise. Real feeds can have changing spreads, longer errors and delays linked to market conditions. This is a measurement exercise with no trading rule.</p>
<p>Run <code>python3 -B estimate.py</code> to rebuild the simulated results. The separate snapshot comparison needs the original files. See the <a href="README.md">study notes</a>, <a href="runs.csv">individual runs</a> and <a href="summary.json">summary</a>.</p>
<p class="muted">Method references include <a href="https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc431.htm">NIST on exponential smoothing</a> and <a href="https://homepages.inf.ed.ac.uk/rbf/CVonline/LOCAL_COPIES/WELCH/kalman.1.html">Welch and Bishop on the Kalman filter</a>.</p></section>
<footer><span>Signal Lab · Current price</span><span>Educational simulation · No investment advice</span></footer>
</main><script>
const worlds={json.dumps(list(example.values()))};
const slider=document.getElementById('tick');
function refresh(){{
 const t=+slider.value;
 document.getElementById('time').textContent=t;
 worlds.forEach((s,i)=>{{
   document.getElementById('c'+i).setAttribute('transform','translate('+(36+t*396/39)+' 0)');
   document.getElementById('read'+i).textContent='Quote '+s.Quote[t].toFixed(2)+' · EMA '+s.EMA[t].toFixed(2)+' · Kalman '+s.Kalman[t].toFixed(2)+' · Confirm '+s.Confirm[t].toFixed(2)+' · True '+s.truth[t].toFixed(2);
 }});
}}
slider.addEventListener('input',refresh);refresh();
const feeds = document.querySelector('#timing fieldset');
function selectFeed(){{
 const active = feeds.querySelector(':checked');
 for (const choice of feeds.querySelectorAll('input')) {{
   document.getElementById(choice.getAttribute('aria-controls')).hidden = choice !== active;
 }}
}}
feeds.addEventListener('change',selectFeed);selectFeed();feeds.hidden=false;
</script></body></html>"""
