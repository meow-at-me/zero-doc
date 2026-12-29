'use strict';

// Both pages use the same local account, but a login never submits user's text.
function connectAccount(request, hasSession) {
  const box = document.getElementById('account');
  const submit = document.getElementById('ai-submit');
  const message = document.createElement('strong');
  const button = document.createElement('button');
  const help = document.createElement('p');
  message.setAttribute('role', 'status');
  button.type = 'button';
  button.id = 'account-action';
  box.append(message, button, help);
  const states = {
    checking: ['AI 연결 확인 중', '', ''],
    signed_out: ['AI 자동 작성', 'ChatGPT로 로그인', '로그인하면 메모로 초안을 만들 수 있습니다.'],
    connected: ['AI 자동 작성 연결됨', '로그아웃', ''],
    pending: ['로그인 대기 중', '로그인 취소', '열린 브라우저에서 ChatGPT 로그인을 마치고 이 화면으로 돌아오세요.'],
    timeout: ['로그인 시간이 지났습니다.', '다시 로그인', ''],
    failed: ['로그인을 마치지 못했습니다.', '다시 로그인', '인터넷 연결과 기본 브라우저를 확인하세요.'],
    error: ['연결 상태를 확인하지 못했습니다.', '다시 확인', '잠시 후 다시 시도하세요.'],
    unavailable: ['AI 연결 프로그램을 찾지 못했습니다.', '다시 확인', '최신 zero-doc 설치판이나 무설치판을 사용하세요.']
  };
  let state = 'checking', timer, loading = false;
  function render(next) {
    state = Object.hasOwn(states, next) ? next : 'error';
    const [label, action, detail] = states[state];
    box.dataset.state = state;
    message.textContent = label;
    button.hidden = !action;
    button.textContent = action;
    button.className = state === 'connected' || state === 'pending' ? 'secondary' : '';
    help.hidden = !detail;
    help.textContent = detail;
    submit.disabled = state !== 'connected';
  }
  async function update(action) {
    if (loading || !hasSession) return;
    loading = true;
    clearTimeout(timer);
    if (state !== 'pending' || action) render('checking');
    try {
      const result = await request('/api/account', action ? {action} : undefined);
      render((await result.json()).state);
    } catch {
      render('error');
    } finally {
      loading = false;
    }
    if (state === 'pending') timer = setTimeout(() => update(), 1200);
  }
  button.onclick = () => {
    if (state === 'connected') {
      if (window.confirm('이 PC의 Codex에서 로그아웃할까요? 같은 로그인을 쓰는 다른 앱에서도 다시 로그인해야 합니다. 저장된 문서는 유지됩니다.')) update('logout');
    } else if (state === 'pending') update('cancel');
    else if (state === 'error' || state === 'unavailable') update();
    else update('login');
  };
  render('checking');
  if (hasSession) update();
  else box.hidden = true;
  return () => update();
}
