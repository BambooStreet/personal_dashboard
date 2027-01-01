// 피드 추천 순서. 비율과 가중치는 여기서만 바꾼다.
export const SETTINGS = {
  topic: { 'physical-ai': .35, jpop: .30, editing: .25, film: .05, discovery: .05 },
  intent: { magazine: .5, news: .3, inspiration: .2 },
  medium: { text: 1 / 3, video: 1 / 3, image: 1 / 3 },
  weight: { interest: .47, fresh: .33, quality: .20 }, // 행동 기록이 생기면 개인 선호도를 더한다
  balance: { topic: 14, intent: 9, medium: 5 },        // 목표에서 한 칸 모자랄 때의 가산점
  repeat: 7,                                           // 최근 20개에 같은 출처가 있을 때마다 감점
  halfLife: { news: 5, magazine: 45, inspiration: 30 }, // 일
  minQuality: 50,
  limit: 120,
  papers: 10,                                          // '주요 논문' 카드에 담을 편수
  base: { 'physical-ai': 45, jpop: 30, editing: 40, film: 45, discovery: 50 },
  tags: {
    VLA: 40, manipulation: 15, 'world-model': 15, tactile: 10, humanoid: 10, 'sim-to-real': 5, funding: -25,
    'back number': 60, 'ASIAN KUNG-FU GENERATION': 60, 'Official髭男dism': 60, 내한: 50, 밴드: 25, 신곡: 10, MV: 15, '라이브 영상': 20, 인터뷰: 10,
    편집: 30, 색보정: 25, '제작 과정': 20, 촬영: 20, 사운드: 15, 'DaVinci Resolve': 15, 'Premiere Pro': 20, 장비: -25,
  },
};
const WINDOW = 20, DAY = 864e5;
const clamp = (n, low, high) => Math.min(high, Math.max(low, n));

export function score(item, now, s = SETTINGS) {
  // 하루 안에서는 순서가 바뀌지 않도록 날짜 단위로 계산한다
  const age = Math.floor(now / DAY) - Math.floor(Date.parse(item.publishedAt) / DAY);
  const interest = clamp((s.base[item.topic] ?? 0) + item.tags.reduce((sum, tag) => sum + (s.tags[tag] ?? 0), 0), 0, 100);
  const fresh = Number.isNaN(age) ? 30 : 100 * .5 ** (Math.max(0, age) / s.halfLife[item.intent]);
  return { interest, fresh, quality: item.quality, total: interest * s.weight.interest + fresh * s.weight.fresh + item.quality * s.weight.quality };
}

const byScore = (a, b) => b.why.total - a.why.total || (b.item.publishedAt ?? '').localeCompare(a.item.publishedAt ?? '') || (a.item.id < b.item.id ? -1 : 1);

// 논문은 글만 있어 피드를 채워 버리므로 카드 하나로 따로 묶는다
export const isPaper = item => item.id.startsWith('arxiv:');
export const papers = (items, now = Date.now(), s = SETTINGS) =>
  items.filter(isPaper).map(item => ({ item, why: score(item, now, s) })).sort(byScore).slice(0, s.papers);

/** 점수순 후보에 주제·목적·매체 균형을 더해 배치한다. 같은 입력과 날짜면 결과가 같다. */
export function rank(items, now = Date.now(), s = SETTINGS) {
  const left = [...new Map(items.map(item => [item.id, item])).values()]
    .filter(item => item.quality >= s.minQuality && !isPaper(item))
    .map(item => ({ item, why: score(item, now, s) }))
    .sort(byScore);
  const out = [];
  while (left.length && out.length < s.limit) {
    const recent = out.slice(1 - WINDOW).map(x => x.item), last = recent.at(-1);
    const count = (key, value) => recent.filter(x => x[key] === value).length;
    const bonus = item => ['topic', 'intent', 'medium'].reduce((sum, key) =>
      sum + s.balance[key] * clamp((s[key][item[key]] ?? 0) * (recent.length + 1) - count(key, item[key]), -2, 2), 0) - s.repeat * count('sourceId', item.sourceId);
    const sameTopic = recent.length > 1 && recent.at(-2).topic === last.topic;
    const otherSource = x => x.item.sourceId !== last?.sourceId;
    const isVLA = x => x.item.tags.includes('VLA');
    let pool = left.filter(x => otherSource(x) && !(sameTopic && x.item.topic === last.topic));
    if (!pool.length) pool = left.filter(otherSource);
    if (!pool.length) pool = left;
    if (out.length === 9 && !out.some(isVLA) && left.some(isVLA)) pool = left.filter(isVLA);
    let best, top = -Infinity;
    for (const x of pool) {
      const value = x.why.total + bonus(x.item);
      if (value > top) [best, top] = [x, value];
    }
    left.splice(left.indexOf(best), 1);
    out.push({ ...best, placed: top });
  }
  return out;
}

export const tally = (list, key) => list.reduce((all, x) => ({ ...all, [x.item[key]]: (all[x.item[key]] ?? 0) + 1 }), {});
