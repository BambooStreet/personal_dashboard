// 상위 결과와 점수 근거 확인: node scripts/top.mjs [개수]
import { readFileSync } from 'node:fs';
import { papers, rank, tally } from '../rank.js';

const feed = JSON.parse(readFileSync(new URL('../feed.json', import.meta.url), 'utf8'));
const list = rank(feed.items, Date.parse(feed.generatedAt)), n = +(process.argv[2] ?? 20);
list.slice(0, n).forEach(({ item, why }, i) => console.log(
  String(i + 1).padStart(2), item.publishedAt?.slice(5, 10) ?? '--', `${item.topic}/${item.intent}/${item.medium}`, `[${item.source}]`, item.title.slice(0, 90),
  `(관심 ${why.interest} 최신 ${why.fresh.toFixed(0)} 품질 ${why.quality}) ${item.tags.join(',')}${item.image ? '' : ' 이미지없음'}`));
papers(feed.items, Date.parse(feed.generatedAt)).forEach(({ item, why }) => console.log('논문', why.total.toFixed(0), `[${item.source}]`, item.title.slice(0, 90)));
console.log(`\n상위 ${n}:`, tally(list.slice(0, n), 'topic'), tally(list.slice(0, n), 'intent'), '\n상위 12 매체:', tally(list.slice(0, 12), 'medium'), '\n전체', list.length);
