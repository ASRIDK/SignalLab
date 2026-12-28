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
@media(max-width:650px){body{font-size:16px}.plots{grid-template-columns:1fr;gap:12px}th,td{padding:7px;font-size:12px}section{padding:27px 0}header{font-size:11px}h1{margin-top:26px}label{gap:10px}.legend{font-size:11px}.read{font-size:12px}}
.compact{display:none}@media(max-width:680px){.compact{display:block}.wide{display:none}}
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


def render(data, example):
    scores = data["cases"]["Main"]["scores"]
    main = table(["Method","Brier ↓","Balanced accuracy","False alarms","Active detected","Delay"],
                 [[m,f'{s["brier"]:.4f}',f'{s["balanced"]:.1%}',f'{s["false_alarm"]:.1%}',
                   f'{s["recall"]:.1%}',f'{s["ticks"]:.2f}'] for m,s in scores.items()],"HMM")
    stress = table(["Condition","Prior","Rolling","HMM","95% interval · HMM − Rolling"],
                   summary_row(data, ["brier","Prior","Rolling","HMM"]))
    calibration = table(["Band","Count","Mean estimate","Active share"],[
        [f"{i*20}–{(i+1)*20}%", f'{r["n"]:,}', f'{r["predicted"]:.1%}', f'{r["observed"]:.1%}']
        for i,r in enumerate(data["reliability"])])
    title = "Is the market quiet right now?"
    start = heading(title,"02 &nbsp; / &nbsp; Regime filtering","#49388a","#efeafb","M3 19H9V8h9v12h9M4 23h21")
    keys = [("Rolling","#b44f14","5 3"),("HMM","#5336a2","none")]
    selected = 78
    chart1 = chart(example, keys,0,1,[0,.25,.5,.75,1],"Probability of the active state through 200 simulated ticks","p",selected,width=846,height=238,bands=example["labels"])
    extent = max(1,int(max(map(abs,example["returns"])))+1)
    raw = chart(example,[("returns","#235b66","none")],-extent,extent,[-extent,0,extent],
                "Simulated signed returns in arbitrary units","r",selected,width=846,height=148,bands=example["labels"])
    mobile1 = chart(example, keys,0,1,[0,.5,1],"Active state probability","pm",selected,
                    width=374,height=206,bands=example["labels"])
    mobile2 = chart(example,[("returns","#235b66","none")],-extent,extent,[-extent,0,extent],
                    "Signed returns","rm",selected,width=374,height=130,bands=example["labels"])
    m = data["model"]
    return start+f"""
<h1>{title}</h1>
<p class="lead">A single large move can fool a short window. Can a model that remembers the last state better estimate whether volatility is high now?</p>
<figure><div class="row"><b>Chance of the active state</b>{key(keys)}</div><div class="wide">{chart1}</div><div class="compact">{mobile1}</div>
<div class="row"><b>Observed returns</b><span class="read">Shaded bands = active in simulation</span></div><div class="wide">{raw}</div><div class="compact">{mobile2}</div>
<label>Inspect tick <output id="time">78</output><input id="tick" type="range" min="0" max="199" step="1" value="78" aria-label="Inspect the return and estimated probability"></label>
<p class="read" id="read"></p>
<figcaption>First 200 ticks of test seed 100. Inspect tick 78, then step forward to see how quickly the estimates adapt. The simulation reveals the true state in lavender for evaluation. Both methods see only the returns up to each tick.</figcaption></figure>
<section><span class="tag">01 · A model with memory</span><h2>Update the odds, one return at a time.</h2>
<p>A hidden Markov model, or HMM, assumes there are two possible states. Quiet returns cluster near zero. Active returns spread further out. First we use the previous probability and estimated switching rates. Then we ask which state better explains today’s observation.</p>
<aside><h3>What the training simulations taught it</h3><p>Quiet to active is estimated at {m["enter"]:.2%} per tick. The reverse rate is {m["leave"]:.2%}. Return standard deviations are {m["quiet"]:.2f} and {m["active"]:.2f}. Both states have zero mean, so high activity tells us nothing about direction.</p></aside>
</section>
<section><span class="tag">02 · Out-of-sample results</span><h2>Where memory helps</h2>
<p>The prior always reports the active share in training. Rolling variance looks back {data["width"]} ticks, a window chosen on separate validation data. Each variance band gets its own estimated probability. All three methods face the same 40 unseen simulations.</p>
{main}
<p class="muted">Brier score is the mean squared probability error. At a 50% threshold, balanced accuracy averages the hit rates for both states. False alarms are the share of quiet ticks called active. Delay counts ticks to the first active call in runs lasting at least eight ticks. Misses count as eight.</p></section>
<section><span class="tag">03 · Calibration</span><h2>When it says 70%, how often is it right?</h2>
<p>Group the 39,000 scored estimates by their probability. The last two columns should be close. The middle bands contain much less evidence than the two ends.</p>
{calibration}
<p class="muted">These counts pool ticks across the held-out paths. Consecutive ticks are correlated, so the counts do not represent independent trials.</p></section>
<section><span class="tag">04 · Stress tests</span><h2>Changing the scale flips the result.</h2>
<p>Keep the original settings and change the world. Try more frequent transitions, similar volatility across states, occasional extreme observations or a 70% rise in both standard deviations.</p>
{stress}
<p class="muted">Brier scores, lower is better. The interval uses 1,000 resamples of 40 paired path differences. A range crossing zero, as for closer states, gives no clear advantage here.</p>
<aside><h3>Why the failure matters</h3><p>After rescaling, quiet observations often look large enough to signal activity. Rolling variance now beats the HMM. The original advantage depended on assumptions that matched the generator.</p></aside></section>
<section><span class="tag">05 · Reproduce</span><h2>Where the labels come from</h2>
<p>The simulator supplies labels for training and evaluation. Actual volatility states are unobserved, and real changes may be gradual. We estimate the current state without using later returns. This experiment makes no claim about future prices.</p>
<p>Run <code>python3 -B regimes.py</code> to rebuild. See <a href="README.md">study notes</a>, <a href="runs.csv">individual runs</a> and <a href="summary.json">summary</a>.</p>
<p class="muted">Read <a href="https://www.cs.cmu.edu/~15281/coursenotes/hmm_pf/index.html">Carnegie Mellon’s notes on filtering</a>, <a href="https://www.ee.columbia.edu/~dpwe/e6820/papers/Rabiner89-hmm.pdf#page=6">Rabiner’s forward procedure</a> and the <a href="https://scikit-learn.org/stable/modules/generated/sklearn.metrics.brier_score_loss.html">binary Brier score definition</a>.</p></section>
<footer><span>Signal Lab · Current regime</span><span>Educational simulation · No investment advice</span></footer>
</main><script>
const data={json.dumps(example)};
const slider=document.getElementById('tick');
function refresh(){{
 const t=+slider.value;
 document.getElementById('time').textContent=t;
 for(const id of ['p','r'])document.getElementById(id).setAttribute('transform','translate('+(36+t*798/199)+' 0)');
 for(const id of ['pm','rm'])document.getElementById(id).setAttribute('transform','translate('+(36+t*326/199)+' 0)');
 document.getElementById('read').textContent='Return '+data.returns[t].toFixed(2)+' · HMM '+(data.HMM[t]*100).toFixed(1)+'% · Rolling '+(data.Rolling[t]*100).toFixed(1)+'% · True state '+(data.labels[t]?'active':'quiet');
}}
slider.addEventListener('input',refresh);refresh();
</script></body></html>"""
