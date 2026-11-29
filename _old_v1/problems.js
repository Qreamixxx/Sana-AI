// PISA-style math item generators.
// Every answer and every solution step is computed HERE, in code, so a
// problem is never graded by the language model. The LLM only tutors.

export const CATEGORIES = {
  quantity: { name: 'Quantity', icon: '🔢', blurb: 'Percentages, prices, rates, scale' },
  change:   { name: 'Change & Relationships', icon: '📈', blurb: 'Linear models, speed, patterns' },
  space:    { name: 'Space & Shape', icon: '📐', blurb: 'Area, volume, Pythagoras' },
  data:     { name: 'Uncertainty & Data', icon: '🎲', blurb: 'Averages, probability, charts' },
};

// ---------- helpers ----------
const rnd = (a, b) => Math.floor(Math.random() * (b - a + 1)) + a;
const pick = (arr) => arr[Math.floor(Math.random() * arr.length)];
const rd = (x, d = 2) => Math.round((x + Number.EPSILON) * 10 ** d) / 10 ** d;
const gcd = (a, b) => (b ? gcd(b, a % b) : Math.abs(a));
export const fmt = (x, d = 2) => String(rd(x, d)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
const money = (x) => `${fmt(x)} zeds`; // "zed" is PISA's fictional currency
const NAMES = ['Aida', 'Timur', 'Dana', 'Arman', 'Mia', 'Leo', 'Zarina', 'Sam', 'Aru', 'Nurlan'];

const num = (value, tol = 0.01, unit = '') => ({ type: 'number', value, tol, unit });
const frac = (n, d) => { const g = gcd(n, d); return { type: 'fraction', num: n / g, den: d / g }; };
const choice = (options, correct) => ({ type: 'choice', options, correct });

// ---------- QUANTITY ----------
function unitPrice(level) {
  const [item, unit, small] = pick([['orange juice', 'L', 'ml'], ['rice', 'kg', 'g'], ['shampoo', 'L', 'ml'], ['washing powder', 'kg', 'g']]);
  const n = level === 3 ? 3 : 2;
  const sizes = [0.5, 0.75, 1, 1.5, 2, 2.5, 3, 5];
  const base = rnd(2, 6);
  for (;;) {
    const qs = []; while (qs.length < n) { const q = pick(sizes); if (!qs.includes(q)) qs.push(q); }
    const ps = qs.map((q) => rd(q * base * (0.8 + Math.random() * 0.4)));
    const ups = ps.map((p, i) => p / qs[i]);
    const sorted = [...ups].sort((a, b) => a - b);
    if ((sorted[1] - sorted[0]) / sorted[0] < 0.04) continue;
    const best = ups.indexOf(sorted[0]);
    const labels = ['A', 'B', 'C'].slice(0, n);
    const show = (q, i) => (level >= 2 && i % 2 === 1 ? `${fmt(q * 1000, 0)} ${small}` : `${fmt(q)} ${unit}`);
    const lines = qs.map((q, i) => `Pack ${labels[i]}: ${show(q, i)} for ${money(ps[i])}`);
    return {
      title: 'Best buy',
      context: `A shop sells ${item} in different packs:\n${lines.join('\n')}`,
      question: `Which pack gives the lowest price per ${unit}?`,
      answer: choice(labels.map((l) => `Pack ${l}`), best),
      steps: [
        ...(level >= 2 ? [`Convert everything to ${unit} first (1 ${unit} = 1000 ${small}).`] : []),
        ...qs.map((q, i) => `Pack ${labels[i]}: ${fmt(ps[i])} ÷ ${fmt(q)} = ${fmt(ups[i], 3)} zeds per ${unit}`),
        `The lowest price per ${unit} is Pack ${labels[best]}.`,
      ],
    };
  }
}

function percent(level) {
  const item = pick(['bicycle', 'jacket', 'tablet', 'pair of headphones', 'backpack']);
  const name = pick(NAMES);
  if (level === 1) {
    const P = rnd(4, 40) * 10, d = pick([10, 15, 20, 25, 30, 40]);
    const ans = P * (1 - d / 100);
    return {
      title: 'Sale price',
      context: `A ${item} costs ${money(P)}. During a sale every price is reduced by ${d}%.`,
      question: `What is the sale price of the ${item}?`,
      answer: num(rd(ans), 0.01, 'zeds'),
      steps: [`${d}% of ${P} = ${fmt(P * d / 100)}`, `${P} − ${fmt(P * d / 100)} = ${fmt(ans)} zeds`],
    };
  }
  if (level === 2) {
    const P = rnd(10, 80) * 10, d = pick([10, 20, 25, 30]), t = pick([5, 8, 10, 12]);
    const after = P * (1 - d / 100), ans = after * (1 + t / 100);
    return {
      title: 'Discount, then tax',
      context: `${name} wants a ${item} with a price tag of ${money(P)}. The shop gives a ${d}% discount. After the discount, a ${t}% sales tax is added.`,
      question: 'How much does the item cost in the end?',
      answer: num(rd(ans), 0.011, 'zeds'),
      steps: [
        `After the discount: ${P} × ${fmt(1 - d / 100)} = ${fmt(after)}`,
        `Adding the tax: ${fmt(after)} × ${fmt(1 + t / 100)} = ${fmt(ans)} zeds`,
        'Note: the two percentages cannot simply be added or subtracted.',
      ],
    };
  }
  const d = pick([20, 25, 40, 50]), O = rnd(6, 60) * 10, S = O * (1 - d / 100);
  return {
    title: 'Original price',
    context: `${name} bought a ${item} in a sale for ${money(S)}. The sale price was ${d}% lower than the original price.`,
    question: 'What was the original price?',
    answer: num(O, 0.01, 'zeds'),
    steps: [
      `The sale price is ${100 - d}% of the original price.`,
      `Original = ${fmt(S)} ÷ ${fmt((100 - d) / 100)} = ${fmt(O)} zeds`,
      `Common mistake: adding ${d}% to the sale price gives ${fmt(S * (1 + d / 100))}, which is wrong.`,
    ],
  };
}

function scaleMap(level) {
  const S = pick([25000, 50000, 100000, 200000]);
  const place = pick(['the school and the lake', 'two villages', 'the campsite and the waterfall', 'the station and the stadium']);
  if (level <= 2) {
    const cm = level === 1 ? rnd(2, 15) : rnd(21, 150) / 10;
    const km = (cm * S) / 100000;
    return {
      title: 'Map scale',
      context: `A map has the scale 1 : ${fmt(S, 0)}. On the map, the distance between ${place} is ${fmt(cm, 1)} cm.`,
      question: 'What is the real distance in kilometres?',
      answer: num(rd(km, 3), 0.01, 'km'),
      steps: [
        `1 cm on the map = ${fmt(S, 0)} cm in reality = ${fmt(S / 100000, 3)} km`,
        `${fmt(cm, 1)} × ${fmt(S / 100000, 3)} = ${fmt(km, 3)} km`,
      ],
    };
  }
  const km = rnd(3, 40), cm = (km * 100000) / S;
  return {
    title: 'Drawing a map',
    context: `Students are drawing a map with scale 1 : ${fmt(S, 0)}. The real distance between ${place} is ${km} km.`,
    question: 'How long should this distance be on the map, in cm?',
    answer: num(rd(cm, 2), 0.01, 'cm'),
    steps: [`${km} km = ${fmt(km * 100000, 0)} cm`, `${fmt(km * 100000, 0)} ÷ ${fmt(S, 0)} = ${fmt(cm)} cm`],
  };
}

// ---------- CHANGE & RELATIONSHIPS ----------
function phonePlans(level) {
  const name = pick(NAMES);
  const a = rnd(3, 12), b = pick([0.2, 0.25, 0.3, 0.4, 0.5]);
  const d = pick([0.05, 0.1, 0.15].filter((x) => x < b));
  const m = rnd(4, 20) * 10;
  const c = rd(a + (b - d) * m);
  const plans = `Plan A: ${money(a)} per month plus ${fmt(b)} zeds per minute.\nPlan B: ${money(c)} per month plus ${fmt(d)} zeds per minute.`;
  if (level === 1) {
    const mins = rnd(5, 30) * 10, cost = a + b * mins;
    return {
      title: 'Phone bill',
      context: `A phone company offers this plan:\n${plans.split('\n')[0]}`,
      question: `${name} talks for ${mins} minutes this month. How much is the bill?`,
      answer: num(rd(cost), 0.01, 'zeds'),
      steps: [`Cost = ${a} + ${fmt(b)} × ${mins}`, `= ${a} + ${fmt(b * mins)} = ${fmt(cost)} zeds`],
    };
  }
  if (level === 2) {
    return {
      title: 'When do plans cost the same?',
      context: `A phone company offers two plans:\n${plans}`,
      question: 'For how many minutes per month do both plans cost the same?',
      answer: num(m, 0.01, 'minutes'),
      steps: [
        `Set the costs equal: ${a} + ${fmt(b)}x = ${fmt(c)} + ${fmt(d)}x`,
        `${fmt(b)}x − ${fmt(d)}x = ${fmt(c)} − ${a}`,
        `${fmt(b - d)}x = ${fmt(c - a)}`,
        `x = ${fmt(c - a)} ÷ ${fmt(b - d)} = ${m} minutes`,
      ],
    };
  }
  const mins = m + pick([-1, 1]) * rnd(3, 10) * 10;
  const A = a + b * mins, B = c + d * mins;
  return {
    title: 'Choosing a plan',
    context: `A phone company offers two plans:\n${plans}`,
    question: `${name} expects to talk ${mins} minutes per month. How many zeds per month does ${name} save by choosing the cheaper plan instead of the other one?`,
    answer: num(rd(Math.abs(A - B)), 0.011, 'zeds'),
    steps: [
      `Plan A: ${a} + ${fmt(b)} × ${mins} = ${fmt(A)}`,
      `Plan B: ${fmt(c)} + ${fmt(d)} × ${mins} = ${fmt(B)}`,
      `Plan ${A < B ? 'A' : 'B'} is cheaper. Saving = ${fmt(Math.max(A, B))} − ${fmt(Math.min(A, B))} = ${fmt(Math.abs(A - B))} zeds`,
    ],
  };
}

function speed(level) {
  const name = pick(NAMES);
  if (level === 1) {
    const v = rnd(8, 18) * 5, t = pick([0.5, 1.5, 2, 2.5, 3]);
    return {
      title: 'Distance',
      context: `A bus travels at an average speed of ${v} km/h.`,
      question: `How far does it travel in ${fmt(t)} hours?`,
      answer: num(v * t, 0.01, 'km'),
      steps: [`distance = speed × time`, `${v} × ${fmt(t)} = ${fmt(v * t)} km`],
    };
  }
  if (level === 2) {
    let v, tm;
    do { v = pick([30, 40, 45, 48, 60, 72, 80, 90]); tm = rnd(2, 24) * 5; } while ((v * tm) % 60 !== 0);
    const dist = (v * tm) / 60;
    return {
      title: 'Travel time',
      context: `${name} cycles ${dist} km on an electric bike at a steady ${v} km/h.`,
      question: 'How many minutes does the trip take?',
      answer: num(tm, 0.01, 'minutes'),
      steps: [`time = distance ÷ speed = ${dist} ÷ ${v} = ${fmt(dist / v, 4)} h`, `${fmt(dist / v, 4)} × 60 = ${tm} minutes`],
    };
  }
  const v1 = rnd(8, 16) * 5;
  let v2; do { v2 = rnd(8, 16) * 5; } while (Math.abs(v2 - v1) < 15);
  const D = rnd(6, 18) * 10;
  const t1 = D / v1, t2 = D / v2, avg = (2 * D) / (t1 + t2);
  return {
    title: 'Average speed of a round trip',
    context: `${name}'s family drives ${D} km to the mountains at an average speed of ${v1} km/h and returns along the same road at ${v2} km/h.`,
    question: 'What is the average speed for the whole round trip, in km/h? (Round to 1 decimal place.)',
    answer: num(rd(avg, 1), 0.11, 'km/h'),
    steps: [
      `Time there: ${D} ÷ ${v1} = ${fmt(t1, 3)} h`,
      `Time back: ${D} ÷ ${v2} = ${fmt(t2, 3)} h`,
      `Average speed = total distance ÷ total time = ${2 * D} ÷ ${fmt(t1 + t2, 3)} ≈ ${fmt(avg, 1)} km/h`,
      `Common mistake: (${v1} + ${v2}) ÷ 2 = ${fmt((v1 + v2) / 2, 1)} is NOT correct, because more time is spent at the lower speed.`,
    ],
  };
}

function patternSvg(a, b) {
  const sq = 12, gap = 2, perRow = 5;
  let x0 = 10, out = '';
  for (let k = 1; k <= 3; k++) {
    const count = a + (k - 1) * b;
    for (let i = 0; i < count; i++) {
      const x = x0 + (i % perRow) * (sq + gap), y = 20 + Math.floor(i / perRow) * (sq + gap);
      out += `<rect x="${x}" y="${y}" width="${sq}" height="${sq}" rx="2" class="tile"/>`;
    }
    out += `<text x="${x0}" y="14" class="svg-label">Figure ${k}</text>`;
    x0 += perRow * (sq + gap) + 30;
  }
  return `<svg viewBox="0 0 ${x0} 110" role="img" aria-label="Tile pattern figures 1 to 3">${out}</svg>`;
}

function pattern(level) {
  const a = rnd(3, 6), b = rnd(2, 4);
  const term = (n) => a + (n - 1) * b;
  const base = {
    context: `A designer makes figures from square tiles. Figure 1 has ${a} tiles, Figure 2 has ${term(2)} tiles, Figure 3 has ${term(3)} tiles, and the pattern continues in the same way.`,
    visual: patternSvg(a, b),
    dataText: `Figure 1: ${a} tiles, Figure 2: ${term(2)}, Figure 3: ${term(3)}.`,
  };
  if (level === 1) {
    const n = rnd(8, 25);
    return { ...base, title: 'Growing pattern', question: `How many tiles are in Figure ${n}?`, answer: num(term(n), 0.01, 'tiles'),
      steps: [`Each figure adds ${b} tiles.`, `Tiles in Figure n = ${a} + ${b} × (n − 1)`, `Figure ${n}: ${a} + ${b} × ${n - 1} = ${term(n)}`] };
  }
  if (level === 2) {
    const n = rnd(12, 40);
    return { ...base, title: 'Which figure?', question: `Which figure uses exactly ${term(n)} tiles?`, answer: num(n, 0.01, ''),
      steps: [`${a} + ${b} × (n − 1) = ${term(n)}`, `${b} × (n − 1) = ${term(n) - a}`, `n − 1 = ${(term(n) - a) / b}, so n = ${n}`] };
  }
  const n = rnd(5, 12), total = (n * (2 * a + (n - 1) * b)) / 2;
  return { ...base, title: 'Tiles for a whole set', question: `How many tiles are needed to build Figures 1 to ${n} (all of them)?`, answer: num(total, 0.01, 'tiles'),
    steps: [`Figure ${n} has ${term(n)} tiles.`, `Sum = number of figures × (first + last) ÷ 2`, `${n} × (${a} + ${term(n)}) ÷ 2 = ${total}`] };
}

// ---------- SPACE & SHAPE ----------
function floorSvg(W, L, w, l) {
  const s = 26, P = 30;
  const pts = [[0, 0], [W - w, 0], [W - w, l], [W, l], [W, L], [0, L]].map(([x, y]) => `${P + x * s},${P + y * s}`).join(' ');
  const t = (x, y, txt, anchor = 'middle') => `<text x="${x}" y="${y}" text-anchor="${anchor}" class="svg-label">${txt}</text>`;
  return `<svg viewBox="0 0 ${W * s + 2 * P + 30} ${L * s + 2 * P}" role="img" aria-label="L-shaped floor plan">
    <polygon points="${pts}" class="shape"/>
    ${t(P + ((W - w) * s) / 2, P - 8, `${W - w} m`)}
    ${t(P - 6, P + (L * s) / 2, `${L} m`, 'end')}
    ${t(P + (W * s) / 2, P + L * s + 18, `${W} m`)}
    ${t(P + W * s + 6, P + ((l + L) * s) / 2, `${L - l} m`, 'start')}
  </svg>`;
}

function floor(level) {
  const W = rnd(6, 10), L = rnd(5, 9), w = rnd(2, W - 3), l = rnd(2, L - 3);
  const area = W * L - w * l;
  const base = {
    context: `The plan shows the floor of a room (not to scale). All corners are right angles.`,
    visual: floorSvg(W, L, w, l),
    dataText: `L-shaped floor: bottom side ${W} m, left side ${L} m, top side ${W - w} m, right side ${L - l} m. A ${w} m × ${l} m rectangle is missing from the top-right corner.`,
  };
  const areaSteps = [`Missing corner: ${W} − ${W - w} = ${w} m wide, ${L} − ${L - l} = ${l} m high`, `Area = ${W} × ${L} − ${w} × ${l} = ${W * L} − ${w * l} = ${area} m²`];
  if (level === 1) return { ...base, title: 'Floor area', question: 'What is the area of the floor in m²?', answer: num(area, 0.01, 'm²'), steps: areaSteps };
  const cov = pick([1.5, 2, 2.5]);
  if (level === 2) {
    const boxes = Math.ceil(area / cov - 1e-9);
    return { ...base, title: 'Buying tiles', question: `One box of tiles covers ${fmt(cov)} m². How many boxes must be bought to cover the floor?`, answer: num(boxes, 0.01, 'boxes'),
      steps: [...areaSteps, `${area} ÷ ${fmt(cov)} = ${fmt(area / cov, 3)}`, `You cannot buy part of a box, so round UP: ${boxes} boxes`] };
  }
  const need = area * 1.1, boxes = Math.ceil(need / cov - 1e-9);
  return { ...base, title: 'Tiles with waste', question: `One box covers ${fmt(cov)} m². The builder adds 10% extra for broken and cut tiles. How many boxes are needed?`, answer: num(boxes, 0.01, 'boxes'),
    steps: [...areaSteps, `With 10% extra: ${area} × 1.1 = ${fmt(need)} m²`, `${fmt(need)} ÷ ${fmt(cov)} = ${fmt(need / cov, 3)} → round up to ${boxes} boxes`] };
}

function tank(level) {
  if (level <= 2) {
    const a = rnd(4, 12) * 10, b = rnd(3, 6) * 10, h = rnd(3, 6) * 10;
    const V = (a * b * h) / 1000;
    const ctx = `An aquarium is shaped like a box: ${a} cm long, ${b} cm wide and ${h} cm high.`;
    const vSteps = [`Volume = ${a} × ${b} × ${h} = ${fmt(a * b * h, 0)} cm³`, `1 litre = 1000 cm³, so ${fmt(V)} litres`];
    if (level === 1) return { title: 'Aquarium volume', context: ctx, question: 'How many litres of water does it hold when full?', answer: num(V, 0.01, 'L'), steps: vSteps };
    const r = pick([4, 5, 6, 8, 10, 12]);
    return { title: 'Filling the aquarium', context: `${ctx} A hose fills it at ${r} litres per minute.`, question: 'How many minutes does it take to fill the empty aquarium? (Round to 1 decimal place.)',
      answer: num(rd(V / r, 1), 0.11, 'minutes'), steps: [...vSteps, `${fmt(V)} ÷ ${r} = ${fmt(V / r, 1)} minutes`] };
  }
  const r = rnd(3, 8) * 10, h = rnd(8, 15) * 10;
  const V = (Math.PI * r * r * h) / 1000;
  return { title: 'Rainwater tank', context: `A cylindrical rainwater tank has an inner radius of ${r} cm and a height of ${h} cm.`,
    question: 'How many litres does it hold when full? (Round to the nearest litre.)',
    answer: num(Math.round(V), Math.max(1.01, V * 0.003), 'L'),
    steps: [`V = π × r² × h = π × ${r}² × ${h}`, `= π × ${r * r * h} ≈ ${fmt(Math.PI * r * r * h, 0)} cm³`, `÷ 1000 ≈ ${Math.round(V)} litres`] };
}

function ladder(level) {
  if (level === 1) {
    const opts = [];
    for (const [a, b, c] of [[3, 4, 5], [5, 12, 13], [8, 15, 17], [6, 8, 10]])
      for (const k of [0.25, 0.5, 1]) if (c * k >= 2.5 && c * k <= 8.5) opts.push([a * k, b * k, c * k]);
    const [base, height, len] = pick(opts);
    return { title: 'How long is the ladder?', context: `A ladder leans against a vertical wall. Its foot is ${fmt(base)} m from the wall and its top touches the wall ${fmt(height)} m above the ground.`,
      question: 'How long is the ladder in metres?', answer: num(len, 0.01, 'm'),
      steps: [`The wall, ground and ladder form a right triangle; the ladder is the hypotenuse.`, `L² = ${fmt(base)}² + ${fmt(height)}² = ${fmt(base * base, 4)} + ${fmt(height * height, 4)} = ${fmt(len * len, 4)}`, `L = √${fmt(len * len, 4)} = ${fmt(len)} m`] };
  }
  const L = rnd(30, 80) / 10, b = rnd(5, Math.floor(L * 4)) / 10;
  const h = Math.sqrt(L * L - b * b);
  if (level === 2) {
    return { title: 'How high does it reach?', context: `A ${fmt(L, 1)} m ladder leans against a wall. Its foot is ${fmt(b, 1)} m from the wall.`,
      question: 'How high up the wall does the ladder reach? (Round to 2 decimal places.)', answer: num(rd(h), 0.011, 'm'),
      steps: [`h² = ${fmt(L, 1)}² − ${fmt(b, 1)}² = ${fmt(L * L, 2)} − ${fmt(b * b, 2)} = ${fmt(h * h, 2)}`, `h = √${fmt(h * h, 2)} ≈ ${fmt(h)} m`] };
  }
  const s = pick([0.3, 0.4, 0.5]);
  const b2 = Math.sqrt(L * L - (h - s) ** 2), move = b2 - b;
  return { title: 'The sliding ladder', context: `A ${fmt(L, 1)} m ladder leans against a wall with its foot ${fmt(b, 1)} m from the wall. The top slips ${fmt(s, 1)} m down the wall.`,
    question: 'How far does the foot of the ladder move away from the wall? (Round to 2 decimal places.)', answer: num(rd(move), 0.021, 'm'),
    steps: [`Height at first: √(${fmt(L, 1)}² − ${fmt(b, 1)}²) ≈ ${fmt(h, 3)} m`, `New height: ${fmt(h, 3)} − ${fmt(s, 1)} = ${fmt(h - s, 3)} m`,
      `New distance from wall: √(${fmt(L, 1)}² − ${fmt(h - s, 3)}²) ≈ ${fmt(b2, 3)} m`, `The foot moves ${fmt(b2, 3)} − ${fmt(b, 1)} ≈ ${fmt(move)} m`] };
}

// ---------- UNCERTAINTY & DATA ----------
function meanMedian(level) {
  const name = pick(NAMES);
  if (level === 1) {
    const xs = Array.from({ length: rnd(5, 7) }, () => rnd(50, 100));
    const sum = xs.reduce((s, x) => s + x, 0), mean = sum / xs.length;
    return { title: 'Mean score', context: `${name}'s test scores this term were: ${xs.join(', ')}.`, question: 'What is the mean (average) score? (Round to 2 decimal places if needed.)',
      answer: num(rd(mean), 0.011, ''), steps: [`Sum = ${xs.join(' + ')} = ${sum}`, `Mean = ${sum} ÷ ${xs.length} = ${fmt(mean)}`] };
  }
  if (level === 2) {
    const xs = Array.from({ length: 6 }, () => rnd(10, 60));
    const s = [...xs].sort((a, b) => a - b), med = (s[2] + s[3]) / 2;
    return { title: 'Median', context: `The number of push-ups six students did in one minute: ${xs.join(', ')}.`, question: 'What is the median?',
      answer: num(med, 0.01, ''), steps: [`Sort the data: ${s.join(', ')}`, `With 6 values the median is the mean of the 3rd and 4th values.`, `(${s[2]} + ${s[3]}) ÷ 2 = ${fmt(med)}`] };
  }
  for (;;) {
    const n = rnd(4, 5), xs = Array.from({ length: n }, () => rnd(55, 95));
    const sum = xs.reduce((s, x) => s + x, 0), need = rnd(60, 100);
    if ((sum + need) % (n + 1) !== 0) continue;
    const M = (sum + need) / (n + 1);
    return { title: 'Score needed', context: `${name} has these test scores: ${xs.join(', ')}. There is one more test left.`, question: `What score does ${name} need on the last test to have a mean of exactly ${M}?`,
      answer: num(need, 0.01, ''), steps: [`For a mean of ${M} over ${n + 1} tests, the total must be ${M} × ${n + 1} = ${M * (n + 1)}`, `Current total: ${sum}`, `Needed: ${M * (n + 1)} − ${sum} = ${need}`] };
  }
}

function probability(level) {
  const r = rnd(2, 7), b = rnd(2, 7), g = rnd(1, 5), n = r + b + g;
  const ctx = `A bag contains ${r} red, ${b} blue and ${g} green marbles. They are identical except for colour.`;
  if (level === 1) return { title: 'Probability', context: `${ctx} One marble is taken at random.`, question: 'What is the probability that it is red? (Give a fraction like 3/8.)',
    answer: frac(r, n), steps: [`Total marbles: ${r} + ${b} + ${g} = ${n}`, `P(red) = ${r}/${n}${gcd(r, n) > 1 ? ` = ${r / gcd(r, n)}/${n / gcd(r, n)}` : ''}`] };
  if (level === 2) return { title: 'Probability of "not"', context: `${ctx} One marble is taken at random.`, question: 'What is the probability that it is NOT green? (Give a fraction.)',
    answer: frac(n - g, n), steps: [`Total: ${n}. Not green: ${r} + ${b} = ${n - g}`, `P(not green) = ${n - g}/${n}`, `(or 1 − ${g}/${n})`] };
  const num_ = r * (r - 1), den = n * (n - 1);
  return { title: 'Two draws', context: `${ctx} Two marbles are taken at random, one after the other, without putting the first one back.`, question: 'What is the probability that BOTH are red? (Give a fraction.)',
    answer: frac(num_, den), steps: [`First red: ${r}/${n}`, `Second red (one red already taken): ${r - 1}/${n - 1}`, `P = ${r}/${n} × ${r - 1}/${n - 1} = ${num_}/${den}${gcd(num_, den) > 1 ? ` = ${num_ / gcd(num_, den)}/${den / gcd(num_, den)}` : ''}`] };
}

function barSvg(labels, vals) {
  const W = 340, H = 200, P = 34, max = Math.ceil(Math.max(...vals) / 100) * 100;
  const bw = (W - P - 10) / labels.length;
  let out = '';
  for (let g = 0; g <= max; g += 100) {
    const y = H - P - ((H - 2 * P) * g) / max;
    out += `<line x1="${P}" x2="${W - 5}" y1="${y}" y2="${y}" class="gridline"/><text x="${P - 4}" y="${y + 4}" text-anchor="end" class="svg-small">${g}</text>`;
  }
  vals.forEach((v, i) => {
    const h = ((H - 2 * P) * v) / max, x = P + i * bw + bw * 0.18;
    out += `<rect x="${x}" y="${H - P - h}" width="${bw * 0.64}" height="${h}" rx="3" class="chart-bar"/>`;
    out += `<text x="${x + bw * 0.32}" y="${H - P - h - 4}" text-anchor="middle" class="svg-small">${v}</text>`;
    out += `<text x="${x + bw * 0.32}" y="${H - P + 16}" text-anchor="middle" class="svg-label">${labels[i]}</text>`;
  });
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Bar chart of visitors per month">${out}</svg>`;
}

function barChart(level) {
  const labels = ['Jan', 'Feb', 'Mar', 'Apr', 'May'];
  const place = pick(['a museum', 'a skating rink', 'a science centre', 'a city library']);
  let vals;
  do { vals = labels.map(() => rnd(12, 48) * 10); } while (!vals.some((v, k) => k > 0 && v > vals[0])); // ensures an increase exists
  const base = { context: `The chart shows the number of visitors to ${place} in the first five months of the year.`, visual: barSvg(labels, vals),
    dataText: `Visitors: ${labels.map((l, i) => `${l} ${vals[i]}`).join(', ')}.` };
  if (level === 1) {
    const mx = Math.max(...vals), mn = Math.min(...vals);
    return { ...base, title: 'Reading a chart', question: 'How many more visitors were there in the busiest month than in the quietest month?', answer: num(mx - mn, 0.01, 'visitors'),
      steps: [`Busiest: ${labels[vals.indexOf(mx)]} with ${mx}`, `Quietest: ${labels[vals.indexOf(mn)]} with ${mn}`, `${mx} − ${mn} = ${mx - mn}`] };
  }
  if (level === 2) {
    const sum = vals.reduce((s, v) => s + v, 0);
    return { ...base, title: 'Monthly average', question: 'What was the mean number of visitors per month?', answer: num(sum / 5, 0.01, 'visitors'),
      steps: [`Total: ${vals.join(' + ')} = ${sum}`, `${sum} ÷ 5 = ${fmt(sum / 5)}`] };
  }
  let i, j;
  const pairs = [];
  for (let a = 0; a < 4; a++) for (let b = a + 1; b < 5; b++) if (vals[b] > vals[a]) pairs.push([a, b]);
  [i, j] = pick(pairs);
  const pct = ((vals[j] - vals[i]) / vals[i]) * 100;
  return { ...base, title: 'Percentage increase', question: `By what percentage did the number of visitors increase from ${labels[i]} to ${labels[j]}? (Round to 1 decimal place.)`,
    answer: num(rd(pct, 1), 0.11, '%'), steps: [`Increase: ${vals[j]} − ${vals[i]} = ${vals[j] - vals[i]}`, `Divide by the STARTING value: ${vals[j] - vals[i]} ÷ ${vals[i]} = ${fmt(pct / 100, 4)}`, `× 100 ≈ ${fmt(pct, 1)}%`] };
}

// ---------- registry ----------
export const GENERATORS = {
  quantity: [unitPrice, percent, scaleMap],
  change: [phonePlans, speed, pattern],
  space: [floor, tank, ladder],
  data: [meanMedian, probability, barChart],
};

// Search terms for the textbook library (problems are in English, textbooks may be in Kazakh or Russian).
export const TOPICS = {
  unitPrice: 'unit price ratio comparison | цена за единицу отношение | бірлік бағасы қатынас',
  percent: 'percentage discount percent of a number | проценты скидка процент от числа | пайыз жеңілдік санның пайызы',
  scaleMap: 'map scale ratio | масштаб карты | карта масштабы',
  phonePlans: 'linear function linear equation | линейная функция линейное уравнение | сызықтық функция сызықтық теңдеу',
  speed: 'speed distance time motion | скорость расстояние время движение | жылдамдық қашықтық уақыт қозғалыс',
  pattern: 'arithmetic progression sequence nth term | арифметическая прогрессия последовательность | арифметикалық прогрессия тізбек',
  floor: 'area of rectangle composite figure | площадь прямоугольника площадь фигуры | тіктөртбұрыштың ауданы фигураның ауданы',
  tank: 'volume of cuboid cylinder litre | объём параллелепипеда цилиндра литр | параллелепипед цилиндр көлемі литр',
  ladder: 'Pythagorean theorem right triangle | теорема Пифагора прямоугольный треугольник | Пифагор теоремасы тік бұрышты үшбұрыш',
  meanMedian: 'arithmetic mean median average | среднее арифметическое медиана | арифметикалық орта медиана',
  probability: 'probability of an event | вероятность события | оқиғаның ықтималдығы',
  barChart: 'bar chart diagram percentage increase | столбчатая диаграмма процентное изменение | бағанды диаграмма пайыздық өзгеріс',
};

export function generate(category, level) {
  const gen = pick(GENERATORS[category]);
  const p = gen(level);
  return { id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`, category, level, topic: TOPICS[gen.name] || '', ...p };
}

// ---------- answer checking ----------
export function parseNumber(raw) {
  let s = String(raw).trim().replace(/[\s ]/g, '')
    .replace(/[^\d.,\-/]/g, '')
    .replace(/(?<!\d)\/|\/(?!\d)/g, ''); // a "/" only counts as a fraction bar between digits (so "km/h" is ignored)
  if (!s) return NaN;
  if (s.includes('/')) {
    const [a, b] = s.split('/').map(parseNumber);
    return b ? a / b : NaN;
  }
  if (s.includes(',') && s.includes('.')) s = s.replace(/,/g, '');
  else if ((s.match(/,/g) || []).length === 1) s = s.replace(',', '.');
  const x = Number(s);
  return Number.isFinite(x) ? x : NaN;
}

export function checkAnswer(problem, input) {
  const a = problem.answer;
  if (a.type === 'choice') return { correct: Number(input) === a.correct, valid: true };
  const x = parseNumber(input);
  if (Number.isNaN(x)) return { correct: false, valid: false };
  if (a.type === 'fraction') return { correct: Math.abs(x - a.num / a.den) < 0.0015, valid: true };
  return { correct: Math.abs(x - a.value) <= a.tol + 1e-9, valid: true };
}

export function answerText(problem) {
  const a = problem.answer;
  if (a.type === 'choice') return a.options[a.correct];
  if (a.type === 'fraction') return `${a.num}/${a.den}`;
  return `${fmt(a.value, 3)}${a.unit ? ' ' + a.unit : ''}`;
}

export function problemText(problem) {
  const a = problem.answer;
  let t = `${problem.context}\n${problem.dataText ? `[Picture data: ${problem.dataText}]\n` : ''}Question: ${problem.question}`;
  if (a.type === 'choice') t += `\nOptions: ${a.options.join(', ')}`;
  return t;
}
