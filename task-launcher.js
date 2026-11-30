;(() => {
  const button = document.createElement('button');
  button.id = 'jarvis-task-launcher';
  button.type = 'button';
  button.title = '待办事项';
  button.setAttribute('aria-label', '待办事项');
  button.innerHTML = '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="5" y="4" width="14" height="17" rx="2"/><path d="m8 10 1.5 1.5L12 9m-4 7h8m-3-5h3"/></svg>';
  const dialog = document.createElement('dialog');
  dialog.setAttribute('aria-label', '待办事项');
  dialog.style.cssText = 'position:fixed;inset:0 0 0 auto;margin:auto 0;width:min(480px,100vw);height:100vh;max-height:none;padding:0;border:1px solid #9db6ca;background:#f3f7fb;color:#163754;z-index:10001';
  const close = document.createElement('button');
  close.textContent = '关闭';
  close.style.cssText = 'width:100%;height:36px;border:0;background:#dce9f4;color:#163754;cursor:pointer';
  const frame = document.createElement('iframe');
  frame.title = 'JARVIS 待办事项';
  frame.style.cssText = 'display:block;width:100%;height:calc(100% - 36px);border:0';
  const url = location.protocol === 'file:' ? 'http://localhost:12393/jarvis/tasks' : '/jarvis/tasks';
  button.onclick = () => { frame.src = url; dialog.showModal(); };
  close.onclick = () => dialog.close();
  dialog.addEventListener('close', () => frame.removeAttribute('src'));
  dialog.append(close, frame);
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
