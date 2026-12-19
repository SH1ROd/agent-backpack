/**
 * Portable EgoLite Xiaohongshu read-only collector.
 * Invoked via ego-browser nodejs wrapper (UTF-8 .mjs with inline absolute config).
 * Never imports Playwright, never reads cookies via CDP, never performs write actions.
 */
const fs = await import('node:fs/promises');
const path = await import('node:path');

async function saveFailure(page, outDir, error) {
  const artifacts = {};
  try {
    const snap = await page.snapshot();
    const p = path.join(outDir, 'error.snapshot.txt');
    await fs.writeFile(p, snap, 'utf8');
    artifacts.snapshot = p;
  } catch (_) {}
  try {
    const html = await page.evaluate(() => document.documentElement.outerHTML);
    const p = path.join(outDir, 'page.html');
    await fs.writeFile(p, html, 'utf8');
    artifacts.html = p;
  } catch (_) {}
  try {
    const p = path.join(outDir, 'error.png');
    await page.screenshot({ path: p });
    artifacts.screenshot = p;
  } catch (_) {}
  try {
    artifacts.url = await page.url();
    artifacts.title = await page.title();
  } catch (_) {}
  const payload = { ok: false, error: String(error), artifacts };
  await fs.writeFile(path.join(outDir, 'error.json'), JSON.stringify(payload, null, 2) + '\n', 'utf8');
  return payload;
}

export async function runJob(config) {
  const outDir = config.outputDir;
  await fs.mkdir(outDir, { recursive: true });

  const start = performance.now();
  const calls = [];
  const op = async (name, fn) => {
    const t0 = performance.now();
    try {
      return await fn();
    } finally {
      calls.push({ name, seconds: Number(((performance.now() - t0) / 1000).toFixed(3)) });
    }
  };

  const spaceTarget = config.spaceId ? Number(config.spaceId) : (config.spaceName || 'xhs-research');
  const task = await op('taskSpace', () => taskSpace(spaceTarget));
  const page = task.page(config.pageLabel || 'p1');
  const summary = {
    route: 'EgoLite',
    action: config.action,
    spaceId: task.spaceId,
    page: page.label,
    at: new Date().toISOString(),
  };

  try {
    if (config.action === 'open-login') {
      await op('goto', () => page.goto('https://www.xiaohongshu.com/explore'));
      await page.waitForTimeout(1500);
      const snap = await op('snapshot', () => page.snapshot());
      const shotPath = path.join(outDir, 'login-page.png');
      await op('screenshot', () => page.screenshot({ path: shotPath }));
      await fs.writeFile(path.join(outDir, 'login-page.snapshot.txt'), snap, 'utf8');
      summary.ok = true;
      summary.url = await page.url();
      summary.screenshot = shotPath;
      summary.next_step = 'Inspect login-page.png; if login is required, run handoff and ask the user to scan/confirm.';
    } else if (config.action === 'handoff') {
      await op('handOff', () => task.handOff());
      summary.ok = true;
      summary.ownership = task.ownership;
      summary.note = 'Handed off to user for authentication/verification. Reuse this same spaceId after user confirms.';
    } else if (config.action === 'check-identity') {
      await op('goto', () => page.goto('https://www.xiaohongshu.com/explore'));
      await page.waitForTimeout(1500);
      const state = await op('readState', () => page.evaluate(() => {
        const u = window.__INITIAL_STATE__?.user?.userInfo;
        const val = u?.value ?? u?._value ?? u ?? null;
        const loginBtn = Boolean(document.querySelector('#login-btn, .login-btn'));
        return {
          url: location.href,
          title: document.title,
          has_login_button: loginBtn,
          user_info: val ? JSON.parse(JSON.stringify(val)) : null,
        };
      }));
      let profileText = '';
      let redId = null;
      const profileLink = await page.evaluate(() => {
        const a = document.querySelector('a[href*="/user/profile/"]');
        return a ? a.href : null;
      });
      if (profileLink && !state.has_login_button) {
        await op('gotoProfile', () => page.goto(profileLink));
        await page.waitForFunction(() => document.body.innerText.includes('小红书号'), undefined, { timeout: 15000 }).catch(() => {});
        profileText = await page.evaluate(() => document.body.innerText.slice(0, 1200));
        const m = profileText.match(/小红书号[：:\s]*([A-Za-z0-9_.-]+)/);
        if (m) redId = m[1];
      }
      const identity = {
        ...state,
        profile_url: profileLink,
        red_id: redId,
        is_logged_in: Boolean(!state.has_login_button && (redId || (state.user_info && !state.user_info.guest && (state.user_info.userId || state.user_info.redId)))),
      };
      await fs.writeFile(path.join(outDir, 'identity.json'), JSON.stringify(identity, null, 2) + '\n', 'utf8');
      if (config.expectedUserId) {
        const actualIds = [
          identity.red_id,
          identity.user_info?.redId,
          identity.user_info?.userId,
          identity.user_info?.user_id,
        ].filter(Boolean).map(String);
        if (!actualIds.includes(String(config.expectedUserId))) {
          throw new Error(`Logged-in identity ${JSON.stringify(actualIds)} does not match expected ${config.expectedUserId}`);
        }
      }
      summary.ok = true;
      summary.is_logged_in = identity.is_logged_in;
      summary.red_id = identity.red_id;
      summary.user_id = identity.user_info?.userId ?? null;
      summary.nickname = identity.user_info?.nickname ?? null;
      summary.identity_file = path.join(outDir, 'identity.json');
    } else if (config.action === 'search') {
      const keyword = config.keyword;
      if (!keyword) throw new Error('search action requires keyword');
      const maxNotes = Number(config.maxNotes || 20);
      const searchUrl = 'https://www.xiaohongshu.com/search_result?keyword=' + encodeURIComponent(keyword) + '&source=web_explore_feed';
      await op('search.goto', () => page.goto(searchUrl));
      await op('search.wait', () => page.waitForFunction(() => {
        const s = window.__INITIAL_STATE__?.search;
        const f = s?.feeds;
        const list = f?.value ?? f?._value ?? [];
        const notes = list.filter(x => x && x.modelType === 'note');
        if (notes.length > 0) return true;
        return Boolean(document.querySelector('.no-result, .empty-container'));
      }, undefined, { timeout: 20000 }));
      await page.waitForTimeout(800);
      const rawSearch = await op('search.extract', () => page.evaluate((limit) => {
        const f = window.__INITIAL_STATE__?.search?.feeds;
        const all = JSON.parse(JSON.stringify(f?.value ?? f?._value ?? []));
        const notes = all.filter(x => x && x.modelType === 'note');
        return {
          keyword_url: location.href,
          total_raw_items: all.length,
          total_notes_loaded: notes.length,
          feeds: notes.slice(0, limit),
        };
      }, maxNotes));
      const searchFile = path.join(outDir, 'search.json');
      await fs.writeFile(searchFile, JSON.stringify(rawSearch, null, 2) + '\n', 'utf8');
      summary.ok = true;
      summary.keyword = keyword;
      summary.search_notes = rawSearch.feeds.length;
      summary.search_file = searchFile;
    } else if (config.action === 'detail') {
      const noteId = config.noteId;
      const xsecToken = config.xsecToken;
      if (!noteId || !xsecToken) throw new Error('detail action requires noteId and xsecToken');
      const maxRoots = Number(config.maxRoots || 20);
      const replyLimit = Number(config.replyLimit || 20);
      const maxScrolls = Number(config.maxScrolls || 12);
      const maxExpandClicks = Number(config.maxExpandClicks || 30);

      const detailUrl = `https://www.xiaohongshu.com/explore/${encodeURIComponent(noteId)}?xsec_token=${encodeURIComponent(xsecToken)}&xsec_source=pc_search`;
      await op('detail.goto', () => page.goto(detailUrl));
      await op('detail.waitReady', () => page.waitForFunction((id) => {
        const entry = window.__INITIAL_STATE__?.note?.noteDetailMap?.[id];
        if (!entry || !entry.note) return false;
        const comments = entry.comments;
        if (!comments) return false;
        const loadedList = Array.isArray(comments.list) ? comments.list : [];
        return Boolean(comments.firstRequestFinish && !comments.loading) || (loadedList.length > 0 && !comments.loading);
      }, noteId, { timeout: 20000 }));

      for (let i = 0; i < maxScrolls; i++) {
        const st = await op('detail.progress', () => page.evaluate((id) => {
          const c = window.__INITIAL_STATE__?.note?.noteDetailMap?.[id]?.comments;
          return { roots: (c?.list ?? []).length, hasMore: c?.hasMore };
        }, noteId));
        if (st.roots >= maxRoots || st.hasMore === false || st.roots === 0) break;
        await op('detail.scroll', () => page.evaluate(() => {
          const nodes = document.querySelectorAll('.parent-comment');
          nodes[nodes.length - 1]?.scrollIntoView({ block: 'end' });
        }));
        const grew = await op('detail.waitRoots', () => page.waitForFunction(({ id, prev }) => {
          const c = window.__INITIAL_STATE__?.note?.noteDetailMap?.[id]?.comments;
          return (c?.list ?? []).length > prev || c?.hasMore === false;
        }, { id: noteId, prev: st.roots }, { timeout: 6000 }).then(() => true).catch(() => false));
        if (!grew) break;
      }

      const skippedLargeThreads = [];
      let expandClicks = 0;
      for (let i = 0; i < maxExpandClicks; i++) {
        const scan = await op('detail.findExpansion', () => page.evaluate(({ id, limitRoots, maxReplies }) => {
          const roots = (window.__INITIAL_STATE__?.note?.noteDetailMap?.[id]?.comments?.list ?? []).slice(0, limitRoots);
          const skipped = [];
          for (const c of roots) {
            const declared = Number(c.subCommentCount || 0);
            if (declared > maxReplies) {
              skipped.push({ comment_id: c.id, declared_sub_comments: declared, loaded_sub_comments: (c.subComments ?? []).length });
              continue;
            }
            const el = document.querySelector('#comment-' + c.id)?.closest('.parent-comment')?.querySelector('.show-more');
            if (el && /展开.*回复/.test(el.innerText)) {
              return { next: { id: c.id, before: (c.subComments ?? []).length, text: el.innerText }, skipped };
            }
          }
          return { next: null, skipped };
        }, { id: noteId, limitRoots: maxRoots, maxReplies: replyLimit }));

        if (i === 0) {
          skippedLargeThreads.push(...scan.skipped);
        }
        if (!scan.next) break;

        await op('detail.ensureUncovered', () => page.evaluate((cid) => {
          const e = document.querySelector('.parent-comment:has(#comment-' + cid + ') .show-more');
          if (!e) return;
          const r = e.getBoundingClientRect();
          const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
          if (!hit || !e.contains(hit)) {
            e.scrollIntoView({ block: 'center' });
          }
        }, scan.next.id));

        await op('detail.expand', () => page.click('.parent-comment:has(#comment-' + scan.next.id + ') .show-more', { label: '展开评论子回复' }));
        expandClicks += 1;

        const replyGrew = await op('detail.waitReplies', () => page.waitForFunction(({ id, cid, before }) => {
          const roots = window.__INITIAL_STATE__?.note?.noteDetailMap?.[id]?.comments?.list ?? [];
          return (roots.find(c => c.id === cid)?.subComments ?? []).length > before;
        }, { id: noteId, cid: scan.next.id, before: scan.next.before }, { timeout: 6000 }).then(() => true).catch(() => false));
        if (!replyGrew) break;
      }

      // Extract ONLY noteDetailMap[noteId] to avoid Vue reactive circular references on .note
      const entry = await op('detail.extract', () => page.evaluate((id) => {
        const raw = window.__INITIAL_STATE__?.note?.noteDetailMap?.[id];
        if (!raw) throw new Error('noteDetailMap entry missing for ' + id);
        return JSON.parse(JSON.stringify(raw));
      }, noteId));

      const detailFile = path.join(outDir, 'detail.json');
      await fs.writeFile(detailFile, JSON.stringify({ feed_id: noteId, data: entry }, null, 2) + '\n', 'utf8');

      const roots = entry.comments?.list ?? [];
      const replies = roots.flatMap(c => c.subComments ?? []);
      const commentPicCount = [...roots, ...replies].reduce((n, c) => n + ((c.pictures ?? []).length), 0);
      const targetCount = replies.filter(r => r.targetComment && r.targetComment.id).length;

      summary.ok = true;
      summary.note_id = noteId;
      summary.title = entry.note?.title ?? null;
      summary.declared_comment_count = entry.note?.interactInfo?.commentCount ?? null;
      summary.root_comments = roots.length;
      summary.sub_replies = replies.length;
      summary.root_has_more = entry.comments?.hasMore ?? null;
      summary.expand_clicks = expandClicks;
      summary.comment_pictures = commentPicCount;
      summary.exact_reply_targets = targetCount;
      summary.skipped_large_threads = skippedLargeThreads;
      summary.completeness = (entry.comments?.hasMore === false && skippedLargeThreads.length === 0) ? 'loaded_visible_comments_unproven_complete' : 'partial';
      summary.detail_file = detailFile;
    } else if (config.action === 'finish') {
      const keep = Array.isArray(config.keepPages) ? config.keepPages : [];
      await op('finish', () => task.finish({ keep }));
      summary.ok = true;
      summary.kept_pages = keep;
    } else {
      throw new Error('Unsupported action: ' + config.action);
    }
  } catch (error) {
    const failure = await saveFailure(page, outDir, error);
    summary.ok = false;
    summary.error = failure.error;
    summary.failure_artifacts = failure.artifacts;
    summary.total_seconds = Number(((performance.now() - start) / 1000).toFixed(3));
    summary.calls = calls;
    await fs.writeFile(path.join(outDir, 'timing.json'), JSON.stringify(summary, null, 2) + '\n', 'utf8');
    console.log(JSON.stringify(summary));
    throw error;
  }

  summary.total_seconds = Number(((performance.now() - start) / 1000).toFixed(3));
  summary.calls = calls;
  await fs.writeFile(path.join(outDir, 'timing.json'), JSON.stringify(summary, null, 2) + '\n', 'utf8');
  console.log(JSON.stringify(summary));
  return summary;
}
