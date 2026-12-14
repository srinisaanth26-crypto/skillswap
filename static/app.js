'use strict';
// All user-supplied text is escaped before insertion into HTML.
const $ = (q, root = document) => root.querySelector(q);
const esc = v => String(v == null ? '' : v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const categories = ['Technology','Design','Business','Languages','Creative','Academics','Other'];
const state = {me:null, people:[], swaps:[], authMode:'login', filter:'all'};
let toastTimer, renderVersion = 0;
const main = $('#main'), modal = $('#modal');
async function api(path, method='GET', data) {
  const options = {method, headers:{'X-SkillSwap':'1'}, credentials:'same-origin'};
  if(data !== undefined){ options.headers['Content-Type']='application/json'; options.body=JSON.stringify(data); }
  const response = await fetch('/api/'+path, options);
  const result = await response.json();
  if(!response.ok){const error=new Error(result.error || 'Request failed.');error.status=response.status;throw error;}
  return result;
}
function toast(message, error=false){
  const el=$('#toast'); el.textContent=message; el.className=error?'show error':'show';
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.className='',3500);
}
function avatar(p,small=false){const color=['mint','violet','blue','peach'].includes(p.color)?p.color:'mint';return `<span class="avatar ${color} ${small?'small':''}" aria-hidden="true">${esc(p.name.split(/\s+/).slice(0,2).map(x=>x[0]).join('').toUpperCase())}</span>`;}
function btn(text,action,cls='primary',extra=''){return `<button class="btn ${cls}" data-action="${action}" ${extra}>${text}</button>`;}
function link(text,page,cls='primary'){return `<a class="btn ${cls}" href="#${page}">${text}</a>`;}
function scene(){return `<div class="scene" aria-hidden="true"><div class="scene-glow"></div><div class="orbit"></div><div class="orbit second"></div><div class="orbit third"></div><div class="core"><div class="core-face">⇄</div><div class="core-face">&lt;/&gt;</div><div class="core-face">✳</div><div class="core-face">◈</div><div class="core-face">+</div><div class="core-face">⇄</div></div><div class="float-card one"><span class="symbol">Py</span><span><b>Python</b><small>Teach a skill</small></span></div><div class="float-card two"><span class="symbol">✳</span><span><b>UI/UX Design</b><small>Learn a skill</small></span></div><div class="float-card three"><span class="symbol">⇄</span><span><b>Mutual growth</b><small>Knowledge exchange</small></span></div><span class="scene-caption">NEXUS / KNOWLEDGE CORE</span></div>`;}
function hero(auth=false){return `<section class="hero"><div class="hero-copy"><div class="eyebrow"><span class="dot"></span> THE CAMPUS SKILL EXCHANGE</div><h1>Trade skills.<br><em>Grow together.</em></h1><p>Connect with curious students, exchange what you know for what you want to learn, and turn your campus into a collaborative learning network.</p>${auth?'':`<div class="hero-actions">${link('Explore students →','discover','primary large')}${link('+ Add your skills','profile','outline large')}</div>`}<div class="hero-foot"><span class="dot"></span><strong>Zero fees.</strong> Real learning, powered by peers.</div></div>${scene()}</section>`;}
function pageHead(kicker,title,description){return `<div class="page-head"><div class="eyebrow"><span class="dot"></span> ${kicker}</div><h1>${title}</h1><p>${description}</p></div>`;}
function chips(skills,kind){const list=skills.filter(s=>s.kind===kind);return `<div class="chips">${list.length?list.map(s=>`<span class="chip ${kind==='learn'?'learn':''}">${esc(s.title)}</span>`).join(''):'<span class="muted hint">No skills added yet</span>'}</div>`;}
function student(p){return `<article class="student"><div class="student-top">${avatar(p)}<div class="identity"><h3>${esc(p.name)}</h3><div class="course">${esc(p.course)}</div></div><span class="match ${p.match?'':'zero'}" title="50% per matching direction">${p.match}% match</span></div><p>${esc(p.bio || 'Ready to learn and share with fellow students.')}</p><div class="skill-group"><span class="skill-label">↗ Can teach</span>${chips(p.skills,'teach')}</div><div class="skill-group"><span class="skill-label">↘ Wants to learn</span>${chips(p.skills,'learn')}</div><div class="student-footer"><small>${p.completed} completed swaps</small>${btn('Request swap ↗','request','primary small',`data-id="${p.id}" ${p.skills.some(s=>s.kind==='teach')?'':'disabled'}`)}</div></article>`;}
function empty(title,desc,action=''){return `<div class="empty"><h3>${title}</h3><p>${desc}</p>${action}</div>`;}
function stat(value,label,icon){return `<div class="stat"><div><strong>${value}</strong><small>${label}</small></div><span class="stat-icon" aria-hidden="true">${icon}</span></div>`;}
function updateHeader(page){
  $('#nav').innerHTML=state.me?['home:Overview','discover:Discover','swaps:My exchanges','profile:My skills'].map(item=>{const [key,label]=item.split(':');return `<a href="#${key}" class="navlink ${page===key?'active':''}" ${page===key?'aria-current="page"':''}>${label}</a>`;}).join(''):'';
  $('#account').innerHTML=state.me?`<div class="account">${avatar(state.me,true)}<span class="name hint">${esc(state.me.name.split(' ')[0])}</span>${btn('Sign out','logout','outline small')}</div>`:'<span class="hint">PEER LEARNING NETWORK</span>';
}
function authView(){const register=state.authMode==='register';return `<div class="auth-shell">${hero(true)}<section class="panel auth-panel"><div class="eyebrow">${register?'JOIN THE COMMUNITY':'WELCOME BACK'}</div><h2>${register?'Create your account':'Sign in to Nexus'}</h2><p>${register?'Start building your campus skill profile.':'Exchange knowledge with your campus peers.'}</p><form data-form="auth">${register?`<div><label for="name">Full name</label><input id="name" name="name" maxlength="60" autocomplete="name" required></div><div><label for="course">Course / department</label><input id="course" name="course" maxlength="80" placeholder="B.Sc. AI & ML" required></div>`:''}<div><label for="email">Email</label><input id="email" name="email" type="email" autocomplete="email" required maxlength="120" placeholder="you@college.edu"></div><div><label for="password">Password</label><input id="password" name="password" type="password" minlength="8" maxlength="128" autocomplete="${register?'new-password':'current-password'}" required placeholder="At least 8 characters"></div><div class="form-error" role="alert"></div><button class="btn primary large" type="submit">${register?'Create account →':'Sign in →'}</button></form><div class="auth-or">${register?'Already a member?':'New to Nexus?'} <button class="auth-switch" data-action="toggle-auth">${register?'Sign in':'Create an account'}</button></div><button class="btn outline" data-action="demo">Explore demo account ↗</button><p class="hint">Demo profiles are fictional and included for judging.</p></section></div>`;}
function homeView(){const count=k=>state.me.skills.filter(s=>s.kind===k).length;return `${hero()}<div class="stat-grid">${stat(state.people.length,'Discoverable peers','◎')}${stat(count('teach'),'Skills I teach','↗')}${stat(count('learn'),'Skills I want to learn','↘')}${stat(state.swaps.filter(s=>s.status==='completed').length,'Completed exchanges','✓')}</div><div class="section-head"><div><div class="eyebrow">PERSONALIZED DISCOVERY</div><h2>Meet your next skill partner.</h2><p>Ranked by overlapping skills you teach and want to learn.</p></div>${link('View all →','discover','outline small')}</div><div class="card-grid">${state.people.slice(0,3).map(student).join('') || empty('No students yet','Invite your peers to register.')}</div><div class="section-head"><div><div class="eyebrow">THE EXCHANGE LOOP</div><h2>Learn without limits.</h2></div></div><div class="steps"><div class="step"><strong>01 / DISCOVER</strong><h3>Find your people</h3><p>Browse student profiles and see who can help you grow.</p></div><div class="step"><strong>02 / CONNECT</strong><h3>Offer a skill</h3><p>Send a two-way skill exchange request. Accept and coordinate in messages.</p></div><div class="step"><strong>03 / GROW</strong><h3>Complete together</h3><p>Both students confirm completion after their learning sessions.</p></div></div>`;}
function discoverView(){return `${pageHead('EXPLORE THE NETWORK','Find your skill partner.','Search by name, course or skill. Filter by the skill you want to learn.')}<div class="filters"><input id="search" type="search" placeholder="Search Python, design, students…" aria-label="Search students"><select id="category" aria-label="Teaching skill category"><option value="all">All categories</option>${categories.map(c=>`<option>${c}</option>`).join('')}</select><select id="match-filter" aria-label="Match score"><option value="all">All matches</option><option value="100">Mutual matches</option><option value="50">50%+ matches</option></select></div><div class="count-label" id="result-count"></div><div class="card-grid" id="results"></div>`;}
function filterPeople(){const q=$('#search').value.trim().toLowerCase(),cat=$('#category').value,match=$('#match-filter').value;const people=state.people.filter(p=>[p.name,p.course,p.bio,...p.skills.map(s=>s.title)].join(' ').toLowerCase().includes(q)&&(cat==='all'||p.skills.some(s=>s.kind==='teach'&&s.category===cat))&&(match==='all'||p.match>=Number(match)));$('#result-count').textContent=`${people.length} student${people.length===1?'':'s'} found · Sorted by match score`;$('#results').innerHTML=people.map(student).join('')||empty('No matching students','Try another search or change your filters.');}
function profileView(){const me=state.me;return `${pageHead('YOUR LEARNING IDENTITY','Build your skill profile.','Tell the community what you can teach and what you want to learn.')}<div class="columns"><section class="panel"><h2>Personal information</h2><div class="student-top">${avatar(me)}<div><h3>${esc(me.name)}</h3><p class="hint">${esc(me.course)}</p></div></div><form data-form="profile" class="profile-form"><div><label for="pname">Full name</label><input id="pname" name="name" value="${esc(me.name)}" required maxlength="60"></div><div><label for="pcourse">Course</label><input id="pcourse" name="course" value="${esc(me.course)}" required maxlength="80"></div><div><label for="bio">Short bio</label><textarea id="bio" name="bio" maxlength="300">${esc(me.bio)}</textarea></div><div class="form-error" role="alert"></div><button class="btn primary" type="submit">Save profile</button></form></section><div class="stack"><section class="panel"><h2>Add a skill</h2><form data-form="skill"><div class="form-row"><div><label for="kind">I want to</label><select id="kind" name="kind"><option value="teach">Teach</option><option value="learn">Learn</option></select></div><div><label for="scat">Category</label><select id="scat" name="category">${categories.map(c=>`<option>${c}</option>`).join('')}</select></div></div><div><label for="skill-title">Skill name</label><input id="skill-title" name="title" required maxlength="50" placeholder="e.g. Python"></div><div class="form-error" role="alert"></div><button class="btn primary" type="submit">+ Add skill</button></form></section><section class="panel"><h2>My skills</h2>${me.skills.length?me.skills.map(s=>`<div class="skill-row"><div><span class="chip ${s.kind==='learn'?'learn':''}">${esc(s.title)}</span><small>${s.kind==='teach'?'Teaching':'Learning'} · ${esc(s.category)}</small></div>${btn('Remove','remove-skill','outline small',`data-id="${s.id}" aria-label="Remove ${esc(s.title)}"`)}</div>`).join(''):empty('No skills yet','Add your first skill above.')}</section></div></div>`;}
function exchange(s){const sent=s.sender===state.me.id, name=sent?s.receiver_name:s.sender_name, done=sent?s.sender_done:s.receiver_done;let actions='';if(s.status==='pending')actions=sent?btn('Cancel request','swap-action','outline small',`data-id="${s.id}" data-value="cancel"`):btn('Accept exchange','swap-action','primary small',`data-id="${s.id}" data-value="accept"`)+btn('Decline','swap-action','outline small',`data-id="${s.id}" data-value="decline"`);if(s.status==='accepted')actions=btn('Open messages','messages','outline small',`data-id="${s.id}"`)+(done?'<span class="hint">Waiting for partner confirmation</span>':btn('Confirm completion','swap-action','primary small',`data-id="${s.id}" data-value="complete"`));if(s.status==='completed')actions=btn('View messages','messages','outline small',`data-id="${s.id}"`);return `<article class="exchange"><div class="exchange-head"><div><div class="eyebrow">${sent?'OUTGOING':'INCOMING'} / #${s.id}</div><h3>${esc(name)}</h3></div><span class="status ${esc(s.status)}">${esc(s.status)}</span></div><div class="exchange-flow"><span class="chip">Teach: ${esc(sent?s.offer:s.want)}</span><span class="muted">⇄</span><span class="chip learn">Learn: ${esc(sent?s.want:s.offer)}</span></div><p>${esc(s.note || 'No introductory message.')}</p><div class="hint">${new Date(s.created*1000).toLocaleString()}</div><div class="exchange-actions">${actions}</div></article>`;}
function swapsView(){const tabs=['all','pending','accepted','completed','declined','cancelled'];const list=state.swaps.filter(s=>state.filter==='all'||s.status===state.filter);return `${pageHead('YOUR EXCHANGE ACTIVITY','My exchanges.','Manage requests, coordinate learning sessions and confirm completed swaps.')}<div class="subnav">${tabs.map(t=>btn(t[0].toUpperCase()+t.slice(1),'filter-swaps',t===state.filter?'primary small':'outline small',`data-value="${t}"`)).join('')}${btn('↻ Refresh','refresh','outline small')}</div><div class="stack">${list.map(exchange).join('')||empty('No exchanges here yet','Find a student and offer a skill in return.',link('Discover students','discover'))}</div>`;}
async function render(){
  const version=++renderVersion;
  const route=location.hash.slice(1);const page=['home','discover','profile','swaps'].includes(route)?route:'home';
  updateHeader(page);
  if(!state.me){main.innerHTML=authView();return;}
  try{
    if(page==='home'||page==='discover'||page==='swaps'){
      const [people,swaps]=await Promise.all([api('discover'),api('swaps')]);
      if(version!==renderVersion)return;state.people=people.people;state.swaps=swaps.swaps;
    }
    if(version!==renderVersion)return;
    main.innerHTML=({home:homeView,discover:discoverView,profile:profileView,swaps:swapsView})[page]();
    if(page==='discover'){filterPeople();$('#search').addEventListener('input',filterPeople);$('#category').addEventListener('change',filterPeople);$('#match-filter').addEventListener('change',filterPeople);}
  }catch(error){if(version!==renderVersion)return;if(error.status===401){state.me=null;render();}else{main.innerHTML=empty('Unable to load page',esc(error.message),btn('Try again','refresh'));}}
}
const nativeDialog = typeof modal.showModal === 'function';
let previousFocus = null;
function modalIsOpen(){return modal.hasAttribute('open');}
function closeModal(){
  if(!modalIsOpen())return;
  if(nativeDialog){modal.close();return;}
  modal.removeAttribute('open');modal.classList.remove('dialog-fallback');
  main.removeAttribute('aria-hidden');
  if(previousFocus && previousFocus.isConnected)previousFocus.focus();
}
function openModal(title,html){
  $('#modal-title').textContent=title;$('#modal-content').innerHTML=html;
  if(modalIsOpen())return;
  if(nativeDialog){modal.showModal();return;}
  previousFocus=document.activeElement;
  modal.classList.add('dialog-fallback');modal.setAttribute('open','');
  main.setAttribute('aria-hidden','true');$('#close-modal').focus();
}
// Fallback keyboard support for browsers without HTMLDialogElement.showModal.
modal.addEventListener('keydown',event=>{
  if(nativeDialog || !modalIsOpen())return;
  if(event.key==='Escape'){event.preventDefault();closeModal();}
  if(event.key==='Tab'){
    const nodes=Array.from(modal.querySelectorAll('button:not([disabled]),input,select,textarea,a[href]'));
    const first=nodes[0],last=nodes[nodes.length-1];
    if(event.shiftKey && document.activeElement===first){event.preventDefault();last.focus();}
    else if(!event.shiftKey && document.activeElement===last){event.preventDefault();first.focus();}
  }
});
function requestModal(id){const p=state.people.find(p=>p.id===id);if(!p)return;const mine=state.me.skills.filter(s=>s.kind==='teach'),theirs=p.skills.filter(s=>s.kind==='teach');if(!mine.length){toast('Add a skill you can teach first.',true);location.hash='profile';return;}const opts=(list,wants)=>[...list].sort((a,b)=>Number(wants.includes(b.title.toLowerCase()))-Number(wants.includes(a.title.toLowerCase()))).map(s=>`<option>${esc(s.title)}</option>`).join('');openModal('Request skill swap',`<div class="notice">Exchange skills with <strong>${esc(p.name)}</strong>. The other student must accept before you can coordinate.</div><form data-form="request" data-id="${id}"><div><label for="offer">I can teach</label><select id="offer" name="offer">${opts(mine,p.skills.filter(s=>s.kind==='learn').map(s=>s.title.toLowerCase()))}</select></div><div><label for="want">I want to learn</label><select id="want" name="want">${opts(theirs,state.me.skills.filter(s=>s.kind==='learn').map(s=>s.title.toLowerCase()))}</select></div><div><label for="note">Introduce yourself (optional)</label><textarea id="note" name="note" maxlength="300" placeholder="Let's exchange skills this week!"></textarea></div><div class="form-error" role="alert"></div><button type="submit" class="btn primary">Send exchange request →</button></form>`);}
async function messages(id){const s=state.swaps.find(s=>s.id===id);if(!s)return;const data=await api(`swaps/${id}/messages`);openModal('Exchange messages',`<div class="notice">Private to the two exchange participants. ${s.status==='completed'?'This exchange is completed.':'Use messages to arrange a study session.'}</div><div class="messages">${data.messages.map(m=>`<div class="message ${m.sender===state.me.id?'mine':''}"><small>${esc(m.name)} · ${new Date(m.created*1000).toLocaleString()}</small><p>${esc(m.body)}</p></div>`).join('')||'<p class="hint">No messages yet. Say hello!</p>'}</div>${s.status==='accepted'?`<form data-form="message" data-id="${id}"><div><label for="body">Message</label><textarea name="body" id="body" maxlength="1000" required placeholder="When are you free to learn?"></textarea></div><div class="form-error" role="alert"></div><button type="submit" class="btn primary">Send message</button></form>`:''}<button class="btn outline small refresh-message" data-action="messages" data-id="${id}">↻ Refresh messages</button>`);const list=$('.messages',modal);list.scrollTop=list.scrollHeight;}
$('#close-modal').addEventListener('click',()=>closeModal());
window.addEventListener('hashchange',render);
document.addEventListener('click',async event=>{
  const el=event.target.closest('[data-action]');if(!el||el.disabled)return;const action=el.dataset.action,id=Number(el.dataset.id);el.disabled=true;
  try{switch(action){
    case 'toggle-auth':state.authMode=state.authMode==='login'?'register':'login';await render();break;
    case 'demo':state.me=(await api('demo','POST',{})).me;location.hash='home';await render();toast('Welcome to the demo workspace.');break;
    case 'logout':await api('logout','POST',{});state.me=null;state.authMode='login';state.people=[];state.swaps=[];closeModal();location.hash='home';await render();break;
    case 'request':requestModal(id);break;
    case 'remove-skill':state.me=(await api(`skills/${id}`,'DELETE')).me;await render();toast('Skill removed.');break;
    case 'filter-swaps':state.filter=el.dataset.value;main.innerHTML=swapsView();break;
    case 'swap-action':await api(`swaps/${id}/action`,'POST',{action:el.dataset.value});await render();toast('Exchange updated.');break;
    case 'messages':await messages(id);break;
    case 'refresh':await render();break;
  }}catch(e){toast(e.message,true);}finally{el.disabled=false;}
});
document.addEventListener('submit',async event=>{
  const form=event.target.closest('[data-form]');if(!form)return;event.preventDefault();const data=Object.fromEntries(new FormData(form));const submit=$('button[type="submit"]',form),error=$('.form-error',form);submit.disabled=true;error.textContent='';
  try{switch(form.dataset.form){
    case 'auth':state.me=(await api(state.authMode,'POST',data)).me;location.hash='home';await render();toast('Welcome, '+state.me.name.split(' ')[0]+'!');break;
    case 'profile':state.me=(await api('profile','POST',data)).me;await render();toast('Profile saved.');break;
    case 'skill':state.me=(await api('skills','POST',data)).me;await render();toast('Skill added.');break;
    case 'request':data.receiver=Number(form.dataset.id);await api('swaps','POST',data);closeModal();toast('Request sent. Track it in My exchanges.');location.hash='swaps';break;
    case 'message':await api(`swaps/${form.dataset.id}/messages`,'POST',data);await messages(Number(form.dataset.id));toast('Message sent.');break;
  }}catch(e){error.textContent=e.message;}finally{submit.disabled=false;}
});
(async()=>{try{state.me=(await api('me')).me;}catch(e){if(e.status!==401)toast('Unable to connect to the server.',true);}await render();})();
