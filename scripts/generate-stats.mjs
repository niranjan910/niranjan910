#!/usr/bin/env node
// Regenerates stats/dark.svg and stats/light.svg from live GitHub data
// (contributions, streaks, commits, top languages) using the same
// hand-built card design the repo already uses — just with real numbers
// instead of numbers baked in by hand.
//
// Requires a GitHub token with `repo` + `read:user` scope (to see private
// contributions/languages) passed as GH_STATS_TOKEN or GITHUB_TOKEN.

import { readFileSync } from 'node:fs';

const TOKEN = process.env.GH_STATS_TOKEN || process.env.GITHUB_TOKEN;
const LOGIN = process.env.STATS_LOGIN || 'niranjan910';
const MAX_LANGUAGES = 12;
const BAR_WIDTH = 808;

if (!TOKEN) {
  console.error('Missing GH_STATS_TOKEN (or GITHUB_TOKEN) env var with repo + read:user scope.');
  process.exit(1);
}

async function ghGraphQL(query, variables) {
  const res = await fetch('https://api.github.com/graphql', {
    method: 'POST',
    headers: {
      Authorization: `bearer ${TOKEN}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ query, variables }),
  });
  const json = await res.json();
  if (json.errors) {
    throw new Error(`GitHub GraphQL error: ${JSON.stringify(json.errors)}`);
  }
  return json.data;
}

async function getContributionYears() {
  const data = await ghGraphQL(
    `query { viewer { contributionsCollection { contributionYears } } }`,
    {}
  );
  return data.viewer.contributionsCollection.contributionYears;
}

async function getYearCalendar(year, now) {
  const yearEnd = new Date(Date.UTC(year, 11, 31, 23, 59, 59));
  const to = yearEnd < now ? yearEnd : now;
  const from = new Date(Date.UTC(year, 0, 1, 0, 0, 0));
  const data = await ghGraphQL(
    `query($from: DateTime!, $to: DateTime!) {
      viewer {
        contributionsCollection(from: $from, to: $to) {
          totalCommitContributions
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }`,
    { from: from.toISOString(), to: to.toISOString() }
  );
  return data.viewer.contributionsCollection;
}

async function getAllLanguages() {
  const sizes = new Map(); // name -> { size, color }
  let cursor = null;
  let hasNextPage = true;
  while (hasNextPage) {
    const data = await ghGraphQL(
      `query($cursor: String) {
        viewer {
          repositories(first: 100, after: $cursor, ownerAffiliations: [OWNER], isFork: false) {
            pageInfo { hasNextPage endCursor }
            nodes {
              languages(first: 10, orderBy: { field: SIZE, direction: DESC }) {
                edges { size node { name color } }
              }
            }
          }
        }
      }`,
      { cursor }
    );
    const repos = data.viewer.repositories;
    for (const repo of repos.nodes) {
      for (const edge of repo.languages.edges) {
        const prev = sizes.get(edge.node.name);
        const size = (prev?.size || 0) + edge.size;
        sizes.set(edge.node.name, { size, color: edge.node.color || '#8a8a8a' });
      }
    }
    hasNextPage = repos.pageInfo.hasNextPage;
    cursor = repos.pageInfo.endCursor;
  }
  return sizes;
}

function computeStreaks(days, todayISO) {
  let longestLen = 0, longestStart = null, longestEnd = null;
  let runLen = 0, runStart = null;
  for (const d of days) {
    if (d.count > 0) {
      if (runLen === 0) runStart = d.date;
      runLen++;
      if (runLen > longestLen) {
        longestLen = runLen;
        longestStart = runStart;
        longestEnd = d.date;
      }
    } else {
      runLen = 0;
      runStart = null;
    }
  }

  let idx = days.length - 1;
  while (idx >= 0 && days[idx].date > todayISO) idx--;
  if (idx >= 0 && days[idx].date === todayISO && days[idx].count === 0) idx--;

  let curLen = 0, curStart = null, curEnd = null;
  while (idx >= 0 && days[idx].count > 0) {
    if (curEnd === null) curEnd = days[idx].date;
    curStart = days[idx].date;
    curLen++;
    idx--;
  }

  return {
    current: { len: curLen, start: curStart, end: curEnd },
    longest: { len: longestLen, start: longestStart, end: longestEnd },
  };
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function fmtDate(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return { y, label: `${MONTHS[m - 1]} ${d}` };
}

function formatDateRange(startISO, endISO) {
  if (!startISO || !endISO) return '—';
  const s = fmtDate(startISO), e = fmtDate(endISO);
  if (s.y === e.y) return `${s.label} – ${e.label}, ${e.y}`;
  return `${s.label}, ${s.y} – ${e.label}, ${e.y}`;
}

function formatPercent(p) {
  if (p < 0.05) return '<0.1%';
  return `${p.toFixed(1)}%`;
}

const THEMES = {
  dark: {
    cardFill: '#0A0F1E', cardStroke: '#24304F',
    accent: '#5CF2FF', text: '#EAF1FF', subtext: '#93A4C8',
  },
  light: {
    cardFill: '#FFFFFF', cardStroke: '#E2E2E2',
    accent: '#4D7C0F', text: '#14171A', subtext: '#6B7280',
  },
};

// Embedded so the card uses the same typefaces as the rest of the README on every device.
const FONT_CSS = [['Display', 'display'], ['Text', 'text']].map(([family, file]) =>
  `@font-face{font-family:'${family}';src:url(data:font/woff2;base64,${readFileSync(new URL(`../fonts/${file}.woff2`, import.meta.url), 'base64')})}`
).join('');

function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function renderStat(x, value, label, range, t) {
  return `<path d="M${x} 212V318" stroke="${t.accent}" stroke-width="4"/>
  <text class="d" x="${x + 20}" y="258" font-size="58" fill="${t.text}">${value.toLocaleString('en-US')}</text>
  <text x="${x + 20}" y="290" font-size="25" fill="${t.subtext}">${label}</text>
  ${range ? `<text x="${x + 20}" y="316" font-size="20" fill="${t.subtext}">${esc(range)}</text>` : ''}`;
}

function renderCard(theme, data) {
  const t = THEMES[theme];
  let barX = 36;
  const segments = data.languages.map((lang) => {
    const rect = `<rect x="${barX}" y="426" width="${Math.max(lang.barWidth - 3, 1)}" height="30" fill="${lang.color}"/>`;
    barX += lang.barWidth;
    return rect;
  }).join('');
  const rows = Math.ceil(data.languages.length / 2);
  const legend = data.languages.map((lang, i) => {
    const x = i < rows ? 36 : 460;
    const y = 508 + (i % rows) * 44;
    return `<rect x="${x}" y="${y - 19}" width="20" height="20" fill="${lang.color}" stroke="${t.subtext}" stroke-opacity=".5"/>
  <text x="${x + 34}" y="${y}" font-size="28" fill="${t.text}">${esc(lang.name)}</text>
  <text class="d" x="${x + 384}" y="${y}" font-size="24" text-anchor="end" fill="${t.accent}">${esc(lang.percentLabel)}</text>`;
  }).join('\n  ');
  const height = 508 + (rows - 1) * 44 + 40;

  return `<svg width="880" height="${height}" viewBox="0 0 880 ${height}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GitHub stats for ${esc(data.login)}">
  <title>GitHub stats for ${esc(data.login)}</title>
  <defs>
    <linearGradient id="g"><stop stop-color="${t.accent}"/><stop offset=".55" stop-color="#6C7BFF"/><stop offset="1" stop-color="#FF6BD6"/></linearGradient>
    <style>${FONT_CSS}
      text { font-family: Text, sans-serif; }
      .d { font-family: Display, sans-serif; }
      .bar { transform-origin: 36px 0; animation: grow 1.2s cubic-bezier(.16,1,.3,1); }
      @keyframes grow { from { transform: scaleX(0); } }
      @media (prefers-reduced-motion: reduce) { .bar { animation: none; } }
    </style>
  </defs>
  <path d="M1 1H850L879 30V${height - 1}H30L1 ${height - 30}Z" fill="${t.cardFill}" stroke="${t.cardStroke}" stroke-width="1.5"/>
  <path d="M1 60V1H120" fill="none" stroke="url(#g)" stroke-width="4"/>
  <text class="d" x="32" y="136" font-size="118" letter-spacing="-3" fill="url(#g)">${data.totalContributions.toLocaleString('en-US')}</text>
  <text x="844" y="98" font-size="34" text-anchor="end" fill="${t.text}">Total</text>
  <text x="844" y="136" font-size="34" text-anchor="end" fill="${t.text}">Contributions</text>
  ${renderStat(36, data.currentStreak.len, 'Current Streak', data.currentStreak.range, t)}
  ${renderStat(332, data.longestStreak.len, 'Longest Streak', data.longestStreak.range, t)}
  ${renderStat(628, data.totalCommits, 'Total Commits', '', t)}
  <path d="M36 352H844" stroke="${t.cardStroke}" stroke-width="1.5"/>
  <text class="d" x="36" y="402" font-size="30" fill="${t.text}">Top Languages</text>
  <g class="bar">${segments}</g>
  ${legend}
</svg>
`;
}

async function main() {
  const now = new Date();
  const todayISO = now.toISOString().slice(0, 10);

  console.error('Fetching contribution years...');
  const years = await getContributionYears();

  console.error(`Fetching calendars for ${years.length} year(s)...`);
  let totalContributions = 0;
  let totalCommits = 0;
  const dayMap = new Map();
  for (const year of years) {
    const collection = await getYearCalendar(year, now);
    totalContributions += collection.contributionCalendar.totalContributions;
    totalCommits += collection.totalCommitContributions;
    for (const week of collection.contributionCalendar.weeks) {
      for (const day of week.contributionDays) {
        dayMap.set(day.date, day.contributionCount);
      }
    }
  }
  const days = [...dayMap.entries()]
    .map(([date, count]) => ({ date, count }))
    .sort((a, b) => (a.date < b.date ? -1 : 1));

  const streaks = computeStreaks(days, todayISO);

  console.error('Fetching language breakdown...');
  const languageSizes = await getAllLanguages();
  const totalLanguageSize = [...languageSizes.values()].reduce((sum, l) => sum + l.size, 0) || 1;
  const languages = [...languageSizes.entries()]
    .sort((a, b) => b[1].size - a[1].size)
    .slice(0, MAX_LANGUAGES)
    .map(([name, { size, color }]) => {
      const percent = (size / totalLanguageSize) * 100;
      return {
        name,
        color,
        percentLabel: formatPercent(percent),
        barWidth: Math.round((percent / 100) * BAR_WIDTH),
      };
    });

  const data = {
    login: LOGIN,
    totalContributions,
    totalCommits,
    currentStreak: { len: streaks.current.len, range: formatDateRange(streaks.current.start, streaks.current.end) },
    longestStreak: { len: streaks.longest.len, range: formatDateRange(streaks.longest.start, streaks.longest.end) },
    languages,
  };

  console.error(
    `Total contributions: ${totalContributions}, current streak: ${data.currentStreak.len}, ` +
    `longest streak: ${data.longestStreak.len}, total commits: ${totalCommits}, languages: ${languages.length}`
  );

  const darkSvg = renderCard('dark', data);
  const lightSvg = renderCard('light', data);

  const fs = await import('node:fs/promises');
  await fs.mkdir('stats', { recursive: true });
  await fs.writeFile('stats/dark.svg', darkSvg);
  await fs.writeFile('stats/light.svg', lightSvg);
  console.error('Wrote stats/dark.svg and stats/light.svg');

  await bustReadmeCache(darkSvg, lightSvg);
}

// raw.githubusercontent.com and browsers cache the stats image by URL, so a
// same-URL update can render stale for viewers even though the file content
// changed. Append a hash of the new content as a query string so the README
// URL itself changes whenever — and only whenever — the card actually does.
async function bustReadmeCache(darkSvg, lightSvg) {
  const { createHash } = await import('node:crypto');
  const fs = await import('node:fs/promises');
  const hash = createHash('sha1').update(darkSvg).update(lightSvg).digest('hex').slice(0, 10);

  let readme;
  try {
    readme = await fs.readFile('README.md', 'utf8');
  } catch {
    return;
  }
  const updated = readme
    .replace(/stats\/dark\.svg(\?[^"')\s]*)?/g, `stats/dark.svg?v=${hash}`)
    .replace(/stats\/light\.svg(\?[^"')\s]*)?/g, `stats/light.svg?v=${hash}`);
  if (updated !== readme) {
    await fs.writeFile('README.md', updated);
    console.error(`Updated README.md cache-busting query to ?v=${hash}`);
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
