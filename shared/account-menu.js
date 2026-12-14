const previewAccounts = [
  { name: 'Personal', plan: 'Plus', short: 72, week: 34, shortReset: 'in 2h 14m', weekReset: 'Thu 09:30' },
  { name: 'Work', plan: 'Business', short: 46, week: 67, shortReset: 'in 1h 05m', weekReset: 'Fri 17:00' },
  { name: 'Backup', plan: 'Plus', short: 100, week: 86, shortReset: 'in 4h 51m', weekReset: 'Sat 14:00' },
  { name: 'Studio', plan: 'Plus', short: 19, week: 52, shortReset: 'in 38m', weekReset: 'Thu 16:30' },
  { name: 'Lab', plan: 'Business', expired: true },
  { name: 'Research', plan: 'Plus', short: 64, week: 77, shortReset: 'in 2h 45m', weekReset: 'Fri 11:00' },
  { name: 'Build', plan: 'Plus', short: 88, week: 61, shortReset: 'in 4h 10m', weekReset: 'Sat 18:00' },
  { name: 'Review', plan: 'Plus', short: 12, week: 27, shortReset: 'in 54m', weekReset: 'Sun 10:00' },
  { name: 'Writing', plan: 'Plus', short: 94, week: 92, shortReset: 'in 3h 20m', weekReset: 'Sun 15:00' },
  { name: 'Archive', plan: 'Plus', expired: true }
];

const menuIcons = {
  check: '<path d="m4 8 2.5 2.5L12 5"/>',
  search: '<circle cx="6.8" cy="6.8" r="3.8"/><path d="m9.7 9.7 2.8 2.8"/>',
  account: '<circle cx="8" cy="8" r="5.75"/><circle cx="8" cy="6.65" r="1.6"/><path d="M4.4 11.9a3.8 3.8 0 0 1 7.2 0"/>',
  back: '<path d="M10 4 6 8l4 4"/>',
  forward: '<path d="m6 4 4 4-4 4"/>',
  plus: '<path d="M8 3.5v9m-4.5-4.5h9"/>',
  reset: '<path d="M3.7 6.5a4.5 4.5 0 1 1 .8 4.8M3.7 3.6v3.1h3.1"/>'
};

function icon(name) {
  return `<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${menuIcons[name]}</svg>`;
}

function ring(value, label) {
  const arc = 'M 13.3 55.7 A 28 28 0 1 1 50.7 55.7';
  return `<svg class="cam-ring" viewBox="0 0 64 64" role="img" aria-label="${label}, ${value}% remaining"><path class="cam-ring-track" d="${arc}"/><path class="cam-ring-value" d="${arc}" pathLength="100" style="--cam-fill: ${value}"/></svg>`;
}

function quota(value, label, reset) {
  return `<div class="cam-quota">${ring(value, label)}
    <div><strong>${value}% <span>left</span></strong><small>${label}</small><small class="cam-reset" aria-label="Resets ${reset}">${icon('reset')} ${reset}</small></div>
  </div>`;
}

function escapeText(value) {
  return String(value).replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[character]);
}

function mountAccountMenu(count, stylesheet, triggerId, liveState) {
  const isLive = Boolean(liveState);
  let accounts = isLive ? liveState.accounts : previewAccounts.slice(0, count);
  let busy = false;
  let status = '';
  let pending;
  let currentRender;
  let limits;
  const request = (action, id) => window.realmAccountAction(JSON.stringify({ action, id }));
  if (isLive) window.realmAccountUpdate = update => {
    accounts = update.accounts;
    liveState = update;
    if (update.busy !== undefined) busy = update.busy;
    if (update.status !== undefined) status = update.status;
    if (update.pending !== undefined) pending = update.pending;
    if (update.limits === null) limits = undefined;
    else if (update.limits !== undefined) limits = update.limits;
    currentRender?.();
  };
  const sectionId = triggerId ? 'realm-account-preview-' + triggerId : 'realm-account-preview';
  let active = 0;
  if (!document.getElementById('realm-account-menu-style')) {
    const style = document.createElement('style');
    style.id = 'realm-account-menu-style';
    style.textContent = stylesheet;
    document.head.append(style);
  }

  function build(menu) {
    const section = document.createElement('section');
    section.id = sectionId;
    section.className = 'cam';
    section.setAttribute('aria-label', 'Model accounts');
    section.innerHTML = `
      <button type="button" class="cam-entry" aria-expanded="false">
        <span>${icon('account')} Model account</span><span><small></small>${icon('forward')}</span>
      </button>
      <div class="cam-panel" hidden>
        <div class="cam-header">
          <button type="button" class="cam-back" aria-label="Back to profile menu">${icon('back')}</button>
          <strong>Model accounts</strong>
          ${accounts.length >= 6 ? `<small class="cam-count" aria-label="${accounts.length} accounts">${accounts.length}</small>` : ''}
        </div>
        <label class="cam-search" ${accounts.length < 6 ? 'hidden' : ''}>${icon('search')}<input type="search" placeholder="Search accounts" aria-label="Search accounts" autocomplete="off"></label>
        <div class="cam-list" aria-label="Choose an account"></div>
        ${isLive ? `<button type="button" class="cam-add">${icon('plus')} <span>Add account</span></button>
        <p class="cam-status" role="status" hidden></p>
        <p class="cam-last-reply" hidden></p>` : ''}
        <div class="cam-usage" aria-label="Active account limits" aria-live="polite"></div>
      </div>`;
    const entry = section.querySelector('.cam-entry');
    const panel = section.querySelector('.cam-panel');
    const back = section.querySelector('.cam-back');
    const usage = section.querySelector('.cam-usage');
    const list = section.querySelector('.cam-list');
    const search = section.querySelector('input');
    const reply = section.querySelector('.cam-last-reply');
    const rows = new Map();
    let previousLimits;
    let previousActive;
    const check = icon('check');

    function createRow(index) {
      const row = document.createElement('button');
      row.type = 'button';
      row.className = 'cam-row';
      row.dataset.previewAccount = String(index);
      row.innerHTML = '<span class="cam-monogram" aria-hidden="true"></span><span class="cam-name"></span><small></small><span class="cam-check" aria-hidden="true">' + check + '</span>';
      rows.set(index, row);
      return row;
    }

    function render() {
      if (isLive) active = accounts.findIndex(account => account.id === liveState.active);
      const current = accounts[active];
      const shortName = current?.name.split('@')[0] ?? '';
      entry.querySelector('small').textContent = shortName;
      entry.querySelector('small').title = current?.name ?? '';
      search.closest('label').hidden = accounts.length < 6;
      usage.dataset.previewActive = String(active);
      if (isLive) {
        const add = section.querySelector('.cam-add');
        add.querySelector('span').textContent = busy ? 'Cancel sign-in' : 'Add account';
        add.disabled = Boolean(pending);
        const message = section.querySelector('.cam-status');
        message.textContent = status;
        message.hidden = !status;
        const last = accounts.find(account => account.id === liveState.lastModelReply);
        reply.textContent = last ? 'Last completed reply · ' + last.name : '';
        reply.title = reply.textContent;
        reply.hidden = !last;
        if (previousLimits !== limits || previousActive !== active || !usage.hasChildNodes()) {
          usage.innerHTML = `<div class="cam-usage-title"><span>Usage remaining</span></div>${
            limits?.length ? limits.map(window => quota(window.remaining, escapeText(window.label), escapeText(window.reset))).join('') :
              `<small class="cam-limit-status" ${limits === undefined ? 'data-loading' : ''}>${limits === undefined ? 'Checking limits…' : 'Limits unavailable'}</small>`
          }`;
        }
      } else if (previousActive !== active) {
        usage.innerHTML = `
          <div class="cam-usage-title"><span>${current.name} limits</span><small>Sample data</small></div>
          ${quota(current.short, '5-hour', current.shortReset)}${quota(current.week, 'Weekly', current.weekReset)}`;
      }
      previousLimits = limits;
      previousActive = active;
      const query = search.value.trim().toLowerCase();
      let visible = 0;
      for (const [index, account] of accounts.entries()) {
        const row = rows.get(index) ?? createRow(index);
        const [avatar, name, label] = row.children;
        const selected = index === active;
        const switching = isLive && pending === account.id;
        const matches = `${account.name} ${account.plan}`.toLowerCase().includes(query);
        row.hidden = !matches;
        if (matches) visible++;
        row.disabled = Boolean(account.expired);
        row.setAttribute('aria-disabled', String(Boolean(busy || pending || account.expired)));
        row.setAttribute('aria-pressed', String(selected));
        row.toggleAttribute('data-switching', switching);
        avatar.textContent = account.name[0]?.toUpperCase() ?? '';
        name.textContent = account.name;
        name.title = account.name;
        label.textContent = account.expired ? 'Sign-in expired' : switching ? 'Switching…' :
          isLive && selected ? 'Next turn' : isLive && account.id === liveState.workspace ? 'Workspace' : account.plan;
        if (row.parentNode !== list) list.append(row);
      }
      for (const [index, row] of rows) {
        if (index >= accounts.length) {
          row.remove();
          rows.delete(index);
        }
      }
      let empty = list.querySelector('.cam-empty');
      if (!empty) {
        empty = document.createElement('div');
        empty.className = 'cam-empty';
        empty.textContent = 'No matching accounts';
        list.append(empty);
      }
      empty.hidden = visible > 0;

    }

    function setOpen(open) {
      panel.hidden = !open;
      entry.hidden = open;
      entry.setAttribute('aria-expanded', String(open));
      menu.toggleAttribute('data-account-picker-open', open);
      if (!open && search) search.value = '';
      render();
      if (!open) entry.focus({ preventScroll: true });
    }

    entry.addEventListener('click', event => {
      setOpen(true);
      if (isLive) request('read');
      if (event.detail === 0) back.focus({ preventScroll: true });
    });
    back.addEventListener('click', () => setOpen(false));
    section.querySelector('.cam-add')?.addEventListener('click', () => request(busy ? 'cancel' : 'add'));
    search?.addEventListener('input', () => {
      render();
      list.scrollTop = 0;
    });
    section.addEventListener('keydown', event => {
      if (panel.hidden) return;
      if (event.key === 'Tab' && isLive) {
        const controls = [...panel.querySelectorAll('button:not(:disabled), input')].filter(node => node.getClientRects().length);
        const index = controls.indexOf(document.activeElement);
        event.preventDefault();
        event.stopPropagation();
        controls[(index + (event.shiftKey ? -1 : 1) + controls.length) % controls.length]?.focus();
        return;
      }
      if (event.key === 'Escape') {
        event.stopPropagation();
        event.preventDefault();
        setOpen(false);
        return;
      }
      if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
      const choices = [...list.querySelectorAll('button:not(:disabled):not([hidden])')];
      if (!choices.length) return;
      const index = choices.indexOf(document.activeElement);
      const next = index < 0 ? 0 : Math.min(choices.length - 1, Math.max(0, index + (event.key === 'ArrowDown' ? 1 : -1)));
      event.preventDefault();
      event.stopPropagation();
      choices[next].focus();
    });
    list.addEventListener('click', event => {
      const button = event.target.closest('button[data-preview-account]');
      if (!button || button.disabled) return;
      const index = Number(button.dataset.previewAccount);
      if (isLive) {
        if (index !== active && !busy && !pending) {
          pending = accounts[index].id;
          status = '';
          render();
          request('select', pending);
        }
        return;
      }
      active = index;
      render();
      if (event.detail === 0) list.querySelector(`[data-preview-account="${active}"]`)?.focus({ preventScroll: true });
    });
    if (isLive) currentRender = render;
    render();
    return section;
  }

  function mount() {
    const trigger = triggerId ? document.getElementById(triggerId) :
      document.querySelector('button[aria-label="Open profile menu"], button[aria-label="Open settings menu"]');
    const controls = trigger?.getAttribute('aria-controls');
    const menus = [...document.querySelectorAll('[role="menu"]')].filter(node => node.getClientRects().length);
    let menu = menus.find(node => (trigger?.id && node.getAttribute('aria-labelledby') === trigger.id) ||
      (controls && node.id === controls));
    if (!menu && isLive) {
      // Signed-in profiles can use a different avatar trigger. Match the
      // native profile menu by its settings and logout items in that case.
      menu = menus.find(node => {
        const items = [...node.querySelectorAll('[role="menuitem"]')];
        return items.some(item => item.textContent.trim() === 'Log out') &&
          items.some(item => /^Settings(?:\s|$)/.test(item.textContent.trim()));
      });
    }
    if (!menu && isLive && controls) {
      const controlled = document.getElementById(controls);
      if (controlled?.getClientRects().length) menu = controlled;
    }
    if (!menu || menu.querySelector('#' + CSS.escape(sectionId))) return;
    menu.dataset.accountMenu = '';
    const identity = menu.firstElementChild;
    const section = build(menu);
    if (identity?.getAttribute('role') === 'menuitem' && identity.getAttribute('aria-disabled') === 'true') identity.after(section);
    else menu.prepend(section);
  }

  new MutationObserver(mount).observe(document.documentElement, {
    childList: true, subtree: true, attributes: true, attributeFilter: ['data-state', 'aria-controls', 'aria-labelledby']
  });
  mount();
}
