'use strict';
const $=id=>document.getElementById(id);
let snapshot=null;
function note(message){$('notice').textContent=message;}
async function api(path,data){
 const options={credentials:'same-origin',headers:{'X-SkillSwap':'1'}};
 if(data!==undefined){options.method='POST';options.headers['Content-Type']='application/json';options.body=JSON.stringify(data);}
 const res=await fetch('/api/admin/'+path,options);
 const result=await res.json();
 if(!res.ok){const err=new Error(result.error||'Request failed');err.status=res.status;throw err;}
 return result;
}
function element(tag,text){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e;}
function cell(row,text){const td=element('td',text);row.append(td);return td;}
function button(label,action,id){const b=element('button',label);b.className=action==='restore'?'secondary':'danger';b.onclick=async()=>{if(!confirm(label+' #'+id+'?'))return;b.disabled=true;try{await api('moderate',{action,id});await load();note('Action recorded.');}catch(e){note(e.message);b.disabled=false;}};return b;}
function students(){
 const root=$('students');root.replaceChildren();
 const q=$('search').value.toLowerCase();
 for(const u of snapshot.users){if(![u.name,u.email,u.course].join(' ').toLowerCase().includes(q))continue;
 const row=element('tr');const who=cell(row,u.name);who.append(element('small',u.email));cell(row,u.course);cell(row,u.suspended?'Suspended':'Active');cell(row).append(button(u.suspended?'Restore':'Suspend',u.suspended?'restore':'suspend',u.id));root.append(row);}
}
function render(){
 const metrics=$('metrics');metrics.replaceChildren();
 for(const [k,label] of Object.entries({users:'Students',skills:'Listed skills',swaps:'All exchanges',completed:'Completed',pending:'Pending',suspended_users:'Suspended'})){const box=element('div',label);box.className='metric';box.append(element('strong',snapshot.counts[k]));metrics.append(box);}
 students();
 $('swaps').replaceChildren();for(const s of snapshot.swaps){const row=element('tr');cell(row,s.sender+' ↔ '+s.receiver);cell(row,s.offer+' ↔ '+s.want);cell(row,s.status);const td=cell(row);if(['pending','accepted'].includes(s.status))td.append(button('Cancel','cancel_swap',s.id));else td.textContent='—';$('swaps').append(row);}
 $('audit').replaceChildren();for(const a of snapshot.audit){const row=element('tr');cell(row,a.action);cell(row,a.target);cell(row,new Date(a.created*1000).toLocaleString());$('audit').append(row);}
}
function showLogin(){snapshot=null;$('dashboard').hidden=true;$('login').hidden=false;$('metrics').replaceChildren();$('students').replaceChildren();$('swaps').replaceChildren();$('audit').replaceChildren();}
async function load(){try{snapshot=await api('dashboard');$('login').hidden=true;$('dashboard').hidden=false;render();note('');}catch(e){if(e.status===401||e.status===503)showLogin();if(e.status!==401)note(e.message);}}
$('login-form').addEventListener('submit',async e=>{e.preventDefault();const input=$('password');try{await api('login',{password:input.value});input.value='';await load();}catch(e){input.value='';note(e.message);}});
$('search').addEventListener('input',()=>{if(snapshot)students();});
$('refresh').addEventListener('click',load);
$('logout').addEventListener('click',async()=>{try{await api('logout',{});showLogin();note('Signed out.');}catch(e){note(e.message);}});
load();