/* Plain-English help: a "?" next to every column, label and term, and a "How to read this page" guide.
   Self-contained: index.html only needs <script src="help.js"></script> at the end of <body>. */
{
const TERMS = [
  [/^Market now/i, 'Market now (1 / X / 2)', 'The bookmaker\'s current chances for home win (1), draw (X) and away win (2), with the bookmaker\'s profit margin taken out so the three add up to 100%. Example: 49% / 25% / 26% means the market thinks the home side wins about half the time.'],
  [/^Since open/i, 'Since open', 'How much each chance has moved, in percentage points, since the bookmaker first priced the match. Green +5 means that outcome is now 5 points more likely in the market\'s eyes, so its odds got shorter (smaller). Red means the odds got longer. A dot means no real change. Money and news move prices, so a big move often means the market learned something.'],
  [/^News$/i, 'News', 'What the watcher spotted: price moves, confirmed line-ups missing regular starters, injury doubts and rotation risk. Gold text marks the most important items, such as line-up news the price hasn\'t reacted to yet.'],
  [/^Goals markets/i, 'Goals markets', 'The chance of each bet winning. "Model" is this tool\'s estimate from past results. "Market" is the bookmaker\'s view, once you enter odds. "Fair odds" are the odds that would exactly match that chance, with no bookmaker profit.'],
  [/^Market$/i, 'Model and market', '"Model" is this tool\'s estimate from past results. "Market" is what the bookmaker odds you entered imply, with the margin removed. In testing the market was more accurate, so trust it first.'],
  [/^Model$/i, 'Model', 'This tool\'s own estimate, worked out from each team\'s past goals, shots on target and expected goals. Use it as a second opinion next to the market.'],
  [/^Fair odds/i, 'Fair odds', 'The odds that match a chance exactly: 1 divided by the probability. A 50% chance has fair odds of 2.00, a 25% chance 4.00. If a bookmaker offers more than the fair odds, the bet is good value. If it offers less, it isn\'t.'],
  [/^Correct score/i, 'Correct score', 'The chance of each exact final score, in %. Rows are home goals and columns are away goals, so row 2, column 1 is a 2-1 home win.'],
  [/^Home win$/i, 'Home win (1)', 'The home team wins. Bookmakers often write it as "1".'],
  [/^Draw$/i, 'Draw (X)', 'The match ends level. Written as "X".'],
  [/^Away win$/i, 'Away win (2)', 'The away team wins. Written as "2". Together these three outcomes are called the 1X2 market.'],
  [/^Home or draw|^Away or draw/i, 'Double chance', 'You win if either of two results happens, for example home win or draw. It wins more often, so it pays less.'],
  [/^Both teams to score/i, 'Both teams to score (BTTS)', '"Yes" wins if both teams score at least once, whatever the result. "No" wins if at least one team fails to score.'],
  [/^Over (\d\.5)|^Under (\d\.5)/i, 'Over / under goals', 'Total goals by both teams. Over 2.5 wins with 3 or more goals, under 2.5 with 2 or fewer. The ".5" means it can never be a tie.'],
  [/^Home team to score|^Away team to score/i, 'Team to score', 'Wins if that team scores at least once.'],
  [/clean sheet/i, 'Clean sheet', 'A team concedes no goals.'],
  [/^Home over 1\.5|^Away over 1\.5/i, 'Team over 1.5 goals', 'That team alone scores 2 or more.'],
  [/^Home odds|^Draw odds|^Away odds/i, '1X2 odds', 'Type in the decimal odds a bookmaker offers for each result, for example 2.10. Decimal odds include your stake: a 1-unit bet at 2.10 returns 2.10, so 1.10 profit.'],
  [/^Over 2\.5 odds|^Under 2\.5 odds/i, 'Over/under 2.5 odds', 'The bookmaker\'s odds for 3+ goals (over) and 0-2 goals (under). With these and the 1X2 odds, the tool works out fair chances for every other market, including both teams to score.'],
  [/^Asian handicap|^Handicap/i, 'Asian handicap', 'A bet where one team gets a head start in goals. A home line of -0.5 means the home team must win. -1.5 means it must win by 2 or more. Lines ending in .25 or .75 split your stake across two lines. The tool uses these odds to judge how many goals each side is expected to score.'],
  [/^Stake/i, 'Stake (units)', 'How much you bet, in units. A unit is your standard bet size, for example 1% of your betting money. Units let you compare results without real amounts.'],
  [/^Pick log/i, 'Pick log', 'Your record of picks, saved in this browser. It shows whether you get better prices than the market\'s final price, the most reliable early sign that your method works.'],
  [/^Profit/i, 'Profit (units)', 'Money won or lost, in units. A win at 2.10 for 1 unit makes +1.10. A loss makes -1.'],
  [/^Return on stake/i, 'Return on stake', 'Profit divided by the total you staked. +5% means you made 5 units for every 100 staked. Over a few dozen bets this is mostly luck, so watch CLV too.'],
  [/^CLV vs fair close/i, 'CLV against the fair closing price', 'Like CLV, but compared with the Betfair exchange closing price with the margin removed. That is the hardest benchmark there is, and beating it is strong evidence of skill.'],
  [/^Edge$/i, 'Edge', 'How much better (or worse) your odds were than fair, after the 15% tax on winnings, using the market\'s fair chance when you logged the pick. After tax, odds of 1.60 pay like 1.51 (1 + 0.60 × 0.85). On a 60% chance that gives 1.51 × 0.60 - 1 = -9%. Accumulator legs show the edge before tax, because the tax comes off the whole slip once. "Value" marks picks at least 2% better than fair. "model" means there was no market price, so the edge uses the model, which is a weaker guide.'],
  [/^Average edge/i, 'Average edge', 'The average edge of your picks against the market\'s fair price. Above 0 means you are finding odds better than fair. Below 0 means that, on average, you are paying the bookmaker\'s margin and should expect to lose over time, however many bets win.'],
  [/^Value picks/i, 'Value picks', 'How many of your picks had odds at least 2% better than the market\'s fair price. Only these are expected to make money in the long run.'],
  [/^Accumulators? won|^Accumulator name/i, 'Accumulator', 'One slip with several picks (legs). Every leg must win, so the odds multiply and so do the chances. Legs logged with the same accumulator name are grouped, and profit counts the slip as one bet.'],
  [/^Suggested bets/i, 'Suggested bets', 'Singles where the price, form, rest days, the next fixture, line-ups and injuries all favour the same team, with nothing against it. The signals are a filter that has not been proven yet: your pick log will show over time whether these picks do better.'],
  [/^Minimum odds/i, 'Minimum odds', 'The lowest Betpawa odds worth taking: fair odds plus 2%, raised to cover the 15% tax on winnings. If Betpawa offers less, skip the bet, however likely the team is to win.'],
  [/^Fair chance/i, 'Fair chance', 'The market\'s chance of the pick winning, from DraftKings odds with the bookmaker\'s margin removed.'],
  [/^Hit rate/i, 'Hit rate', 'The share of settled bets that won. On its own it says little: winning 90% of bets at odds of 1.10 still loses money. Compare it with the break-even hit rate.'],
  [/^Break-even hit rate/i, 'Break-even hit rate', 'The share of bets you need to win just to break even at the odds you took, after the 15% tax on winnings. Heavy favourites at 1.30 need 80%. Your hit rate must beat this over many bets to make a profit.'],
  [/^Average odds/i, 'Average odds', 'The average decimal odds of your settled bets. Short odds (below 1.50) win often but pay little, so one loss wipes out several wins.'],
  [/^Average CLV|^CLV$/i, 'CLV (closing line value)', 'How your odds compare with the final odds just before kick-off. You took 2.10 and it closed at 1.90: CLV = 2.10 / 1.90 - 1 = +10.5%. Positive CLV means you got a better price than the market\'s final, best-informed view. Over hundreds of bets, positive CLV predicts profit far better than wins and losses do.'],
  [/^Beat the close/i, 'Beat the close', 'How many of your picks got better odds than the closing price. More than half is a good sign.'],
  [/^Closing odds/i, 'Closing odds', 'The odds just before kick-off, when the market knows the most. Picks logged from "This week" get these filled in automatically.'],
  [/^Result$/i, 'Result', 'Won, lost or void (stake returned). Filled in automatically for picks logged from "This week".'],
  [/^Played \(W-D-L\)/i, 'Played (W-D-L)', 'Matches this season: wins, draws, losses.'],
  [/^Goals for \/ against/i, 'Goals for / against', 'Average goals scored and conceded per match.'],
  [/^xG for \/ against/i, 'xG (expected goals)', 'How many goals a team\'s chances were worth, based on where and how each shot was taken. It shows if a team has been lucky or unlucky: scoring well above its xG usually doesn\'t last.'],
  [/^Both teams scored/i, 'Both teams scored', 'Share of this team\'s matches where both sides scored.'],
  [/^Over 2\.5 goals$/i, 'Over 2.5 goals', 'Share of matches with 3 or more goals in total.'],
  [/^This season$/i, 'This season', '"All" is every league match this season. "At home" or "Away" is only the matches at that venue.'],
  [/^Head to head/i, 'Head to head', 'Recent league meetings between these two teams. Squads change a lot, so this matters much less than current form.'],
  [/^Check a price/i, 'Check a price', 'Enter a bookmaker\'s odds to see the market\'s fair chances for every bet, then enter the odds for your pick to see whether it is good value.'],
  [/^This week/i, 'This week', 'Upcoming matches, refreshed every 15 minutes, with price moves, line-up news, injury doubts and rotation risk. Click a match to analyse it.'],
  [/^Past records/i, 'Past records', 'Each team\'s results this season. The last six results show left to right, oldest first: W win, D draw, L loss.'],
  [/^Elo/i, 'Elo rating', 'A single strength number per team that goes up when it wins and down when it loses, by more when the result is a surprise. 100 points of difference is roughly a 64% chance for the stronger side, before home advantage.'],
];
const GUIDE = `

<div class="hp-grid">
  <div class="card"><h3>Odds and chances</h3>
    <p><b>Decimal odds</b> show what 1 unit returns if it wins, stake included. 2.50 returns 2.50, so 1.50 profit.</p>
    <p><b>Chance = 1 / odds.</b> 2.50 means 40%, 2.00 means 50% and 1.50 means 67%.</p>
    <p><b>Margin.</b> A bookmaker's chances add up to more than 100%, say 105%. The extra 5% is its profit. The tool removes it to get <b>fair</b> chances, which add up to exactly 100%.</p>
    <p><b>Shortening</b> means the odds get smaller because the market thinks it's more likely. <b>Drifting</b> means the odds get bigger.</p></div>
  <div class="card"><h3>Reading a row in This week</h3>
    <p class="hp-ex">Brentford v Newcastle<br>Market now <b>49% / 25% / 26%</b><br>Since open <b class="dn">-4</b> / <b class="up">+2</b> / <b class="up">+3</b></p>
    <p>The market gives Brentford a 49% chance of winning, a draw 25% and Newcastle 26%.</p>
    <p>Since the first price, Brentford's chance fell 4 points (their odds got longer) and Newcastle's rose 3 (their odds got shorter). Money or news has moved towards Newcastle.</p>
    <p><b>How to use it:</b> if you like a side, the earlier price is often the better one. Moves of 4+ points get flagged.</p></div>
  <div class="card"><h3>Is a bet good value?</h3>
    <p>Enter the 1X2 and over/under odds in Check a price, then the odds for your pick.</p>
    <p class="hp-ex">Market fair chance for both teams to score: <b>55%</b><br>Fair odds = 1 / 0.55 = <b>1.82</b><br>Bookmaker offers <b>1.95</b><br>Edge = 1.95 × 0.55 - 1 = <b class="up">+7%</b></p>
    <p>Positive means better than fair. Negative means you're paying the margin. When model and market disagree, trust the market. In testing it was right far more often.</p></div>
  <div class="card"><h3>Knowing if it works: CLV</h3>
    <p class="hp-ex">You took Lazio at <b>2.40</b>. At kick-off it was <b>2.10</b>.<br>CLV = 2.40 / 2.10 - 1 = <b class="up">+14%</b></p>
    <p>You beat the market's final price. Wins and losses take hundreds of bets to mean anything. Average CLV shows within a few dozen bets whether you're finding value.</p>
    <p><b>Aim for:</b> average CLV above 0, and beating the close on more than half of your picks.</p></div>
  <div class="card"><h3>News flags</h3>
    <p><b>Price shortening</b>: an outcome's chance rose 4+ points since the market opened.</p>
    <p><b>Without N regulars</b>: the confirmed XI is missing players who started at least 3 of the team's last 6 league games. "Price has not moved" in gold is the strongest signal: news the market may not have priced yet.</p>
    <p><b>Rotation risk</b>: a cup or European match within a few days, so the manager may rest players.</p>
    <p><b>Doubts (75%)</b>: Premier League players listed as injured or ill, with their chance of playing.</p></div>
  <div class="card"><h3>Words you'll see</h3>
    <p><b>1X2</b>: home win (1), draw (X), away win (2).</p>
    <p><b>BTTS</b>: both teams to score.</p>
    <p><b>Over/under 2.5</b>: 3+ goals or 0-2 goals.</p>
    <p><b>xG</b>: expected goals, the quality of chances.</p>
    <p><b>Unit</b>: your standard stake.</p>
    <p><b>Steam</b>: a sudden, sharp price move.</p></div>
</div>
<p class="note">Tap or hover the <span class="hp-q" aria-hidden="true">?</span> beside any heading, label or column for a short explanation.</p>`;

const css = `.hp-q{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;margin-inline-start:6px;border-radius:50%;border:1px solid var(--line);background:var(--card);color:var(--dim);font:600 12px/1 Barlow,system-ui,sans-serif;cursor:help;vertical-align:middle;padding:0;min-height:0;position:relative}
.hp-q::after{content:"";position:absolute;inset:-12px}
.hp-q:hover,.hp-q:focus-visible{color:var(--ink);border-color:var(--acc);outline:none}
#hp-pop{position:fixed;z-index:50;max-width:min(340px,calc(100vw - 24px));background:var(--card);color:var(--ink);border:1px solid var(--acc);border-radius:10px;padding:12px 14px;font-size:15px;line-height:1.45;box-shadow:0 8px 30px rgba(0,0,0,.35);display:none}
#hp-pop b{display:block;font-family:"Barlow Condensed",Barlow,sans-serif;font-size:18px;margin-bottom:4px}
.hp-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:16px}
.hp-grid p{margin:0 0 8px}.hp-ex{background:color-mix(in srgb,var(--acc) 12%,transparent);border-radius:8px;padding:10px 12px}
label.hp-l{display:inline-block}label.hp-l+.hp-q{margin-bottom:4px}
#how-wrap{margin-top:16px;border:1px solid var(--line);border-radius:12px;padding:0 16px;background:var(--band)}#how-wrap[open]{padding-bottom:16px}#how-wrap summary{font-weight:600;color:var(--ink)}`;
const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);

// the guide section, after "This week" (or before the predictor where there is no "This week")
const sec = document.createElement('section'); sec.id = 'how'; sec.innerHTML = GUIDE;
const week = document.getElementById('week');
const det = document.createElement('details'); det.id = 'how-wrap';
det.innerHTML = '<summary>How to read this page, in plain English</summary>'; det.appendChild(sec);
(week || document.querySelector('.pick'))?.before(det);
try { if (localStorage.getItem('hp-seen') !== '1') det.open = true; } catch (e) {}
det.addEventListener('toggle', () => { try { localStorage.setItem('hp-seen', '1'); } catch (e) {} });

// "?" buttons
const pop = document.createElement('div'); pop.id = 'hp-pop'; pop.setAttribute('role', 'tooltip'); document.body.appendChild(pop);
let openBtn = null;
function show(btn) {
  const t = TERMS[+btn.dataset.t]; if (!t) return;
  pop.innerHTML = ''; const b = document.createElement('b'); b.textContent = t[1]; pop.append(b, document.createTextNode(t[2]));
  pop.style.display = 'block';
  const r = btn.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
  let x = Math.min(Math.max(12, r.left + r.width / 2 - w / 2), innerWidth - w - 12);
  let y = r.bottom + 8; if (y + h > innerHeight - 8) y = Math.max(8, r.top - h - 8);
  pop.style.left = x + 'px'; pop.style.top = y + 'px'; openBtn = btn; btn.setAttribute('aria-expanded', 'true');
}
function hide() { pop.style.display = 'none'; openBtn?.setAttribute('aria-expanded', 'false'); openBtn = null; }
const SEL = 'h2,h3,th,label,.legend span,#mk td:first-child,#lstats span.note,#rec td:first-child,#rec th';
function text(el) { let s = ''; for (const n of el.childNodes) if (n.nodeType === 3) s += n.textContent; else if (n.nodeType === 1 && !n.classList.contains('hp-q') && n.tagName !== 'INPUT' && n.tagName !== 'SELECT') s += n.textContent; return s.trim(); }
function decorate() {
  for (const el of document.querySelectorAll(SEL)) {
    if (el.querySelector(':scope > .hp-q') || el.nextElementSibling?.classList.contains('hp-q') || el.closest('#how') || el.closest('#hp-pop')) continue;
    const s = text(el); if (!s) continue;
    const i = TERMS.findIndex(t => t[0].test(s)); if (i < 0) continue;
    const b = document.createElement('button'); b.type = 'button'; b.className = 'hp-q'; b.textContent = '?';
    b.dataset.t = i; b.setAttribute('aria-label', 'What does ' + TERMS[i][1] + ' mean?'); b.setAttribute('aria-expanded', 'false');
    if (el.tagName === 'LABEL') { el.classList.add('hp-l'); el.after(b); } else el.appendChild(b);
  }
}
document.addEventListener('click', e => {
  const b = e.target.closest('.hp-q');
  if (b) { e.preventDefault(); e.stopPropagation(); if (openBtn === b) hide(); else show(b); return; }
  if (!e.target.closest('#hp-pop')) hide();
}, true);
document.addEventListener('mouseover', e => { const b = e.target.closest?.('.hp-q'); if (b && matchMedia('(hover:hover)').matches) show(b); });
document.addEventListener('mouseout', e => { const b = e.target.closest?.('.hp-q'); if (b && b === openBtn && matchMedia('(hover:hover)').matches && !b.contains(e.relatedTarget)) hide(); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') hide(); });
addEventListener('scroll', hide, true);
let q = 0; new MutationObserver(() => { if (!q) q = requestAnimationFrame(() => { q = 0; decorate(); }); }).observe(document.body, { childList: true, subtree: true });
decorate();
}
