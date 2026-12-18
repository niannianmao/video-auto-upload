/**
 * 抖音 Cookie 导出器 —— 从已登录的 Chrome/Edge 导出 Playwright storage_state JSON。
 *
 * 输出格式与 myUtils/login.py 的 context.storage_state() 一致：
 * {
 *   "cookies": [{ name, value, domain, path, expires, httpOnly, secure, sameSite }],
 *   "origins": [{ origin, localStorage: [{ name, value }] }]
 * }
 *
 * 关键点：
 * - chrome.cookies API 能拿到 httpOnly cookie（document.cookie 拿不到），这是用扩展的价值。
 * - Chrome 的 sameSite 是小写枚举，Playwright 期望首字母大写，需要映射。
 * - 只导出抖音系域名（douyin.com / bytedance.com）的 cookie，避免带上无关的敏感 cookie。
 */

const TARGET_DOMAINS = ['douyin.com', 'bytedance.com'];

// Chrome -> Playwright 的 sameSite 映射
function mapSameSite(s) {
  switch ((s || '').toLowerCase()) {
    case 'strict': return 'Strict';
    case 'lax': return 'Lax';
    case 'no_restriction': return 'None';
    case 'unspecified':
    default: return 'Lax'; // Playwright 默认值
  }
}

function isTargetDomain(domain) {
  const d = (domain || '').toLowerCase().replace(/^\./, '');
  return TARGET_DOMAINS.some(suffix => d === suffix || d.endsWith('.' + suffix));
}

function setStatus(msg, type) {
  const el = document.getElementById('status');
  el.textContent = msg;
  el.className = type || '';
}

/** 读取某个标签页的 localStorage（通过 content script 注入） */
async function readLocalStorage(tabId) {
  try {
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId },
      func: () => {
        const items = [];
        try {
          for (let i = 0; i < localStorage.length; i++) {
            const key = localStorage.key(i);
            items.push({ name: key, value: localStorage.getItem(key) });
          }
        } catch (e) {}
        return { href: location.href, items };
      },
    });
    return result;
  } catch (e) {
    // chrome:// 页面、未加载完成的页面会注入失败，跳过即可
    return null;
  }
}

async function exportCookies() {
  const btn = document.getElementById('exportBtn');
  btn.disabled = true;
  setStatus('正在读取 Cookie...', '');

  try {
    // 1) 拿到所有 cookie 并过滤抖音系域名
    const allCookies = await chrome.cookies.getAll({});
    const dyCookies = allCookies.filter(c => isTargetDomain(c.domain));

    if (dyCookies.length === 0) {
      setStatus('未找到抖音 Cookie。请先在 Chrome 打开并登录 https://creator.douyin.com', 'err');
      btn.disabled = false;
      return;
    }

    // 2) 映射成 Playwright 格式
    const cookies = dyCookies.map(c => ({
      name: c.name,
      value: c.value,
      domain: c.domain,
      path: c.path || '/',
      expires: (c.expirationDate && c.expirationDate > 0) ? Math.floor(c.expirationDate) : -1,
      httpOnly: !!c.httpOnly,
      secure: !!c.secure,
      sameSite: mapSameSite(c.sameSite),
    }));

    // 3) 找到打开的抖音标签页，读取每个页面 origin 的 localStorage
    const tabs = await chrome.tabs.query({ url: '*://*.douyin.com/*' });
    const originsMap = new Map();
    for (const tab of tabs) {
      const info = await readLocalStorage(tab.id);
      if (!info || !info.items || info.items.length === 0) continue;
      let origin;
      try {
        origin = new URL(info.href).origin;
      } catch (e) {
        continue;
      }
      originsMap.set(origin, info.items);
    }
    const origins = Array.from(originsMap, ([origin, localStorage]) => ({ origin, localStorage }));

    // 4) 组装 storage_state
    const storageState = { cookies, origins };
    const json = JSON.stringify(storageState, null, 2);

    // 5) 下载为文件
    const account = (document.getElementById('account').value || '').trim();
    const safeAccount = account.replace(/[^\w\u4e00-\u9fa5-]/g, '_');
    const filename = safeAccount ? `douyin_${safeAccount}.json` : 'douyin.json';
    const blob = new Blob([json], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    await chrome.downloads.download({ url, filename, saveAs: true });
    // 延迟释放，避免下载未完成
    setTimeout(() => URL.revokeObjectURL(url), 60000);

    // 6) 展示关键 cookie（打码）
    const keyNames = ['sessionid', 'uid_tt', 'ssid', 'ttwid'];
    const keyLines = keyNames
      .map(n => dyCookies.find(c => c.name === n))
      .filter(Boolean)
      .map(c => `  - ${c.name}: ${c.value.slice(0, 12)}...`);
    const keyText = keyLines.length ? '\n关键 Cookie:\n' + keyLines.join('\n') : '';

    setStatus(
      `导出成功: ${filename}\n` +
      `Cookie: ${cookies.length} 个 | 页面 localStorage: ${origins.length} 组` +
      keyText +
      '\n\n把文件放到宿主机 cookiesFile/ 并在数据库登记账号后即可使用。',
      'ok'
    );
  } catch (e) {
    setStatus('导出失败: ' + (e && e.message ? e.message : String(e)), 'err');
  } finally {
    btn.disabled = false;
  }
}

document.getElementById('exportBtn').addEventListener('click', exportCookies);
