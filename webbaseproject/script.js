// Shared script used by index.html (login/register)
// Pages other than index load inline small scripts for their own logic

// --- simple client-side auth using localStorage ---
// NOTE: This is demo-only. Do not use in production for real auth.

(function(){
  if(!document.getElementById('authForm')) return; // only run on index.html

  const LS_USERS = 'cc_users_v1';
  const LS_TOKEN = 'cc_token';
  const LS_USER = 'cc_user';

  // ensure a demo user exists
  (function ensureDemo(){
    const raw = localStorage.getItem(LS_USERS);
    const users = raw ? JSON.parse(raw) : [];
    const demoExists = users.some(u=>u.email === 'demo@demo.com');
    if(!demoExists){
      users.push({ email:'demo@demo.com', password:'123456', firstName:'Demo', lastName:'User', contact:'', village:'', district:'' });
      localStorage.setItem(LS_USERS, JSON.stringify(users));
    }
  })();

  const form = document.getElementById('authForm');
  const toggle = document.getElementById('toggleAuth');
  const regFields = document.getElementById('registerFields');
  const authTitle = document.getElementById('authTitle');
  const authMsg = document.getElementById('authMessage');
  let isRegister = false;

  toggle.addEventListener('click', function(e){
    e.preventDefault();
    isRegister = !isRegister;
    regFields.classList.toggle('hidden', !isRegister);
    authTitle.innerText = isRegister ? 'Register' : 'Login';
    toggle.innerText = isRegister ? 'Already have an account? Login' : "Don't have an account? Register";
    authMsg.innerText = '';
  });

  form.addEventListener('submit', function(e){
    e.preventDefault();
    authMsg.innerText = '';
    const email = document.getElementById('email').value.trim().toLowerCase();
    const password = document.getElementById('password').value;
    if(!email || !password) { authMsg.innerText = 'Email & password required'; return; }

    const raw = localStorage.getItem(LS_USERS);
    const users = raw ? JSON.parse(raw) : [];

    if(isRegister){
      // simple validation
      if(users.some(u=>u.email === email)){ authMsg.innerText = 'User already exists'; return; }
      const newUser = {
        email,
        password,
        firstName: document.getElementById('firstName').value.trim(),
        lastName: document.getElementById('lastName').value.trim(),
        contact: document.getElementById('contact').value.trim(),
        village: document.getElementById('village').value.trim(),
        district: document.getElementById('district').value.trim()
      };
      users.push(newUser);
      localStorage.setItem(LS_USERS, JSON.stringify(users));
      // auto-login after register
      const token = 'demo-token-' + Date.now();
      localStorage.setItem(LS_TOKEN, token);
      localStorage.setItem(LS_USER, JSON.stringify(newUser));
      location.href = 'home.html';
    } else {
      const found = users.find(u => u.email === email && u.password === password);
      if(!found){ authMsg.innerText = 'Invalid credentials'; return; }
      const token = 'demo-token-' + Date.now();
      localStorage.setItem(LS_TOKEN, token);
      localStorage.setItem(LS_USER, JSON.stringify(found));
      location.href = 'home.html';
    }
  });
})();