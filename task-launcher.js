;(() => {
  const button = document.createElement('button');
  button.id = 'jarvis-task-launcher';
  button.type = 'button';
  button.title = '待办事项';
  button.setAttribute('aria-label', '待办事项');
  button.innerHTML = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="5" y="4" width="14" height="17" rx="2"/><path d="m8 10 1.5 1.5L12 9m-4 7h8m-3-5h3"/></svg>';
  const dialog = document.createElement('dialog');
  dialog.setAttribute('aria-label', '待办事项');
  dialog.style.cssText = 'position:fixed;inset:0 auto 0 0;margin:0;width:min(430px,100vw);height:100dvh;max-width:100vw;max-height:none;padding:0;border:0;background:#18181b;color:#f4f4f5;z-index:10001';
  const header = document.createElement('header');
  header.style.cssText = 'height:64px;padding:12px 16px;display:flex;align-items:center;justify-content:space-between';
  const title = document.createElement('strong');
  title.textContent = '待办事项';
  const dismiss = document.createElement('button');
  dismiss.textContent = '×';
  dismiss.setAttribute('aria-label', '关闭待办事项');
  dismiss.style.cssText = 'width:40px;height:40px;border:1px solid #71717a;border-radius:6px;background:#27272a;color:#fafafa;font-size:22px;cursor:pointer';
  header.append(title, dismiss);
  const footer = document.createElement('footer');
  footer.style.cssText = 'height:58px;padding:8px 16px;display:flex;justify-content:flex-end';
  const close = document.createElement('button');
  close.textContent = '关闭';
  close.style.cssText = 'padding:0 16px;border:1px solid #71717a;border-radius:6px;background:#27272a;color:#fafafa;cursor:pointer';
  footer.append(close);
  const frame = document.createElement('iframe');
  frame.title = 'JARVIS 待办事项';
  frame.style.cssText = 'display:block;width:100%;height:calc(100% - 122px);border:0';
  const url = location.protocol === 'file:' ? 'http://localhost:12393/jarvis/tasks' : '/jarvis/tasks';
  button.onclick = () => {
    const sidebar = button.parentElement?.parentElement?.parentElement;
    const width = sidebar?.getBoundingClientRect().width;
    if (width >= 280 && width <= 560) dialog.style.width = width + 'px';
    frame.src = url;
    dialog.showModal();
    dismiss.focus();
  };
  close.onclick = dismiss.onclick = () => dialog.close();
  dialog.addEventListener('click', event => {
    if (event.target === dialog && event.clientX > dialog.getBoundingClientRect().right) dialog.close();
  });
  dialog.addEventListener('close', () => frame.removeAttribute('src'));
  dialog.append(header, frame, footer);
  document.body.append(dialog);
  function attach() {
    if (button.isConnected) return;
    for (const candidate of document.querySelectorAll('#root button')) {
      const toolbar = candidate.parentElement;
      if (!toolbar) continue;
      const peers = [...toolbar.children];
      const bounds = toolbar.getBoundingClientRect();
      if (peers.length !== 5 || bounds.left > 80 || bounds.top > 150 ||
          !peers.every(peer => peer.matches('button') && peer.querySelector('svg'))) continue;
      button.className = candidate.className;
      toolbar.append(button);
      break;
    }
  }
  new MutationObserver(attach).observe(document.querySelector('#root'), {subtree:true, childList:true});
  attach();
})();
