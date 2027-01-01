// Writes the moments that need a sound: node timing.mjs > timing.json
import * as S from './scenes.mjs';
console.log(JSON.stringify({ ...S.T, beats: S.BEATS, pile: [S.passes(90), S.passes(1160)], swaps: S.SWAPS, saw: S.SAW, turned: S.TURNED, dive: S.DIVE, typed: S.TYPED, enter: S.ENTER, hits: S.HITS, near: S.NEAR, bars: [S.barAt(208), S.barAt(1600)], red: S.RED, sort: S.SORT, rows: S.ROWS, buzz: S.BUZZ, asked: S.ASKED, called: S.CALLED, answer: S.ANSWER, go: S.GO, ends: S.N.race.map(r => r[1]), jump: S.JUMP, there: S.THERE, hit: S.HIT }, null, 1));
