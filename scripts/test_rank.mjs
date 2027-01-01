// node --test scripts/test_rank.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { SETTINGS, papers, rank, tally } from '../rank.js';

const NOW = Date.parse('2027-01-01T03:00:00Z');
const make = (n, more) => Array.from({ length: n }, (_, i) => ({
  id: `${more.sourceId}-${i}`, sourceId: 's', title: 't', topic: 'physical-ai', intent: 'news', medium: 'text', tags: [], quality: 70,
  publishedAt: new Date(NOW - i * 36e5).toISOString(), ...more, ...(more.sourceId && { sourceId: `${more.sourceId}${i % 3}` }) }));
// 모든 주제·목적·매체 조합이 넉넉한 시험용 후보
const full = ['physical-ai', 'jpop', 'editing', 'film', 'discovery'].flatMap(topic => ['magazine', 'news', 'inspiration'].flatMap(intent =>
  ['text', 'video', 'image'].flatMap(medium => make(6, { sourceId: `${topic}-${intent}-${medium}`, topic, intent, medium, tags: topic === 'physical-ai' ? ['VLA'] : topic === 'jpop' ? ['밴드'] : topic === 'editing' ? ['편집'] : [] }))));
const near = (actual, expected, slack) => { for (const k in expected) assert.ok(Math.abs((actual[k] ?? 0) - expected[k]) <= slack, `${k}: ${actual[k]} ≠ ${expected[k]}`); };
const runs = (list, key) => list.reduce((r, x, i) => (r.now = i && list[i - 1].item[key] === x.item[key] ? r.now + 1 : 1, r.max = Math.max(r.max, r.now), r), { now: 0, max: 0 }).max;

test('후보가 충분하면 목표 비율에 가깝다', t => {
  const list = rank(full, NOW), top = list.slice(0, 20);
  t.diagnostic(JSON.stringify([tally(top, 'topic'), tally(top, 'intent'), tally(list.slice(0, 12), 'medium')]));
  near(tally(top, 'intent'), { magazine: 10, news: 6, inspiration: 4 }, 1);
  near(tally(list.slice(0, 12), 'medium'), { text: 4, video: 4, image: 4 }, 1);
  near(tally(top, 'topic'), { 'physical-ai': 7, jpop: 6, editing: 5, film: 1, discovery: 1 }, 1);
  assert.ok(Object.keys(tally(list.slice(0, 6), 'topic')).length >= 3);
  assert.ok(runs(top, 'sourceId') === 1 && runs(top, 'topic') <= 2);
});

test('논문은 피드에서 빠지고 점수순으로 따로 묶인다', () => {
  const list = make(15, { sourceId: 'arxiv', tags: ['VLA'] }).map((x, i) => ({ ...x, id: `arxiv:${i}`, quality: i === 7 ? 95 : 70 }));
  assert.equal(rank([...list, ...full], NOW).filter(x => x.item.id.startsWith('arxiv:')).length, 0);
  const top = papers([...full, ...list], NOW);
  assert.equal(top.length, SETTINGS.papers);
  assert.equal(top[0].item.id, 'arxiv:7');
  assert.deepEqual(papers(full, NOW), []);
});

test('한 출처가 쏟아져도 상단을 도배하지 않는다', () => {
  const flood = make(300, { tags: ['VLA', 'manipulation'], quality: 95 }).map(x => ({ ...x, id: 'f' + x.id + x.publishedAt, sourceId: 'arxiv' }));
  const top = rank([...flood, ...full.filter(x => x.topic !== 'physical-ai')], NOW).slice(0, 20);
  assert.ok(top.filter(x => x.item.sourceId === 'arxiv').length <= 9);
  assert.ok(runs(top, 'sourceId') === 1);
});

test('첫 10개에 VLA가 들어간다', () => {
  const weak = make(1, { sourceId: 'old', tags: ['VLA'], quality: 50, publishedAt: '2020-01-01T00:00:00Z' });
  assert.ok(rank([...full.filter(x => x.topic !== 'physical-ai'), ...weak], NOW).slice(0, 10).some(x => x.item.tags.includes('VLA')));
});

test('같은 날 같은 입력은 순서가 같고, 부족하면 중복 없이 끝난다', () => {
  const ids = list => list.map(x => x.item.id);
  assert.deepEqual(ids(rank(full, NOW)), ids(rank([...full].reverse(), NOW + 6 * 36e5)));
  const one = make(5, { sourceId: 'x' }).map(x => ({ ...x, sourceId: 'x' }));
  assert.equal(new Set(ids(rank([...one, ...one], NOW))).size, 5);
  assert.equal(rank([...one, ...one], NOW).length, 5);
  assert.deepEqual(rank([], NOW), []);
  assert.equal(rank(full, NOW).length, SETTINGS.limit);
});

test('날짜가 없거나 미래여도 점수가 깨지지 않고, 품질 미달은 빠진다', () => {
  const odd = [null, 'x', '2027-01-01T20:00:00Z'].map((publishedAt, i) => ({ ...full[0], id: 'o' + i, publishedAt }));
  const list = rank([...odd, { ...full[0], id: 'low', quality: 40 }], NOW);
  assert.equal(list.length, 3);
  assert.ok(list.every(x => Number.isFinite(x.why.total) && x.why.fresh <= 100));
});
