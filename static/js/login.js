document.addEventListener('DOMContentLoaded', () => {
  const { $, $$ } = window.Homi;
  const loginForm = $('#lf-login');
  const signupForm = $('#lf');
  const modeButtons = $$('[data-auth-mode]');

  function setMode(mode) {
    const isSignup = mode === 'signup';
    if (loginForm) loginForm.hidden = isSignup;
    if (signupForm) signupForm.hidden = !isSignup;
    modeButtons.forEach((btn) => {
      btn.setAttribute('aria-pressed', String(btn.dataset.authMode === mode));
    });
  }

  modeButtons.forEach((btn) => {
    btn.addEventListener('click', () => setMode(btn.dataset.authMode));
  });

  const usnRe = /^4MC\d{2}[A-Z]{2}\d{3}$/;

  function bindUsnInput(inputEl, errEl) {
    if (!inputEl) return;
    inputEl.addEventListener('input', () => {
      inputEl.value = inputEl.value.toUpperCase();
      inputEl.removeAttribute('aria-invalid');
      if (errEl) errEl.textContent = '';
    });
  }

  const uLogin = $('#usn-login');
  const pwLogin = $('#pw-login');
  bindUsnInput(uLogin, $('#ue-login'));
  if (pwLogin) {
    pwLogin.addEventListener('input', () => {
      pwLogin.removeAttribute('aria-invalid');
      $('#pe-login').textContent = '';
    });
  }

  if (loginForm) {
    loginForm.addEventListener('submit', (e) => {
      const val = uLogin.value.trim().toUpperCase();
      uLogin.value = val;
      if (!usnRe.test(val)) {
        e.preventDefault();
        uLogin.setAttribute('aria-invalid', 'true');
        $('#ue-login').textContent = val
          ? 'That doesn’t look like an MCE USN. Try the format 4MC24CS089.'
          : 'Enter your USN to continue.';
        uLogin.focus();
        return;
      }
      if (!pwLogin.value) {
        e.preventDefault();
        pwLogin.setAttribute('aria-invalid', 'true');
        $('#pe-login').textContent = 'Enter your password.';
        pwLogin.focus();
      }
    });
  }

  const uSignup = $('#usn');
  const pwSignup = $('#pw-signup');
  const nameSignup = $('#nm');
  bindUsnInput(uSignup, $('#ue'));
  if (pwSignup) {
    pwSignup.addEventListener('input', () => {
      pwSignup.removeAttribute('aria-invalid');
      $('#pe-signup').textContent = '';
    });
  }
  if (nameSignup) {
    nameSignup.addEventListener('input', () => {
      nameSignup.removeAttribute('aria-invalid');
      $('#ne').textContent = '';
    });
  }

  if (signupForm) {
    signupForm.addEventListener('submit', (e) => {
      const val = uSignup.value.trim().toUpperCase();
      uSignup.value = val;
      if (!usnRe.test(val)) {
        e.preventDefault();
        uSignup.setAttribute('aria-invalid', 'true');
        $('#ue').textContent = val
          ? 'That doesn’t look like an MCE USN. Try the format 4MC24CS089.'
          : 'Enter your USN to continue.';
        uSignup.focus();
        return;
      }
      if (!pwSignup.value || pwSignup.value.length < 8) {
        e.preventDefault();
        pwSignup.setAttribute('aria-invalid', 'true');
        $('#pe-signup').textContent = 'Use a password with at least 8 characters.';
        pwSignup.focus();
        return;
      }
      if (!nameSignup.value.trim()) {
        e.preventDefault();
        nameSignup.setAttribute('aria-invalid', 'true');
        $('#ne').textContent = 'Enter your name so seniors know who they are talking to.';
        nameSignup.focus();
      }
    });
  }
});
