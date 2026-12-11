(()=>{"use strict";
const BASE="https://ojytykqpvonxvepprgbh.supabase.co",KEY="sb_publishable_rSKAEYqQheFAljUmro6uGA_MmBm-l3w",TOKEN="gw_customer_access_token";
const $=id=>document.getElementById(id),status=s=>$("gwAccountStatus").textContent=s;
const money=x=>new Intl.NumberFormat("en-ZA",{style:"currency",currency:"ZAR"}).format(Number(x||0));
let offset=0,busy=false,generation=0;const token=()=>sessionStorage.getItem(TOKEN)||"";
const node=(tag,value,cls)=>{const el=document.createElement(tag);el.textContent=String(value??"");if(cls)el.className=cls;return el};
function signedOut(message=""){generation++;sessionStorage.removeItem(TOKEN);$("gwAccountLogin").hidden=false;$("gwAccountPrivate").hidden=true;$("gwAccountIdentity").textContent="";$("gwAccountOrders").replaceChildren();$("gwAccountReceipt").replaceChildren();$("gwAccountDetail").hidden=true;$("gwAccountPassword").value="";status(message)}
async function call(path,body,auth=token()){
 const headers={apikey:KEY,"Content-Type":"application/json"};if(auth)headers.Authorization="Bearer "+auth;
 const res=await fetch(BASE+path,{method:body===undefined?"GET":"POST",headers,body:body===undefined?undefined:JSON.stringify(body),cache:"no-store"});
 const data=await res.json().catch(()=>null);if(!res.ok){const e=Error(res.status===401?"Your session is invalid or expired. Sign in again.":res.status===403?"Confirm your email address before signing in.":"Unable to complete the request. Please try again.");e.status=res.status;throw e}return data;
}
const api=body=>call("/functions/v1/customer-account",body);
function err(e){if(e.status===401||e.status===403)signedOut(e.message);else status(e.message||"Unable to load your account.")}
async function load(next=false){
 const turn=generation;status("Loading your orders…");
 try{const result=await api({action:"customer_orders",offset:next?offset:0});if(turn!==generation)return;
 if(!Array.isArray(result?.items))throw Error("Order history is unavailable.");
 if(!next){offset=0;$("gwAccountOrders").replaceChildren();$("gwAccountDetail").hidden=true}
 if(!result.items.length&&!next)$("gwAccountOrders").append(node("p","No orders yet. Browse the store to find the right part."));
 for(const order of result.items){const row=node("div","","gwAccountOrder"),info=node("div","");info.append(node("strong","Order #"+order.order_number),node("span",String(order.order_status||"pending")+" · Payment: "+String(order.payment_status||"pending")),node("span",money(order.total)));const b=node("button","VIEW ORDER");b.type="button";b.addEventListener("click",()=>detail(order.order_id));row.append(info,b);$("gwAccountOrders").append(row)}
 offset+=result.items.length;$("gwAccountNext").hidden=result.items.length<50;status("Order history updated.");
 }catch(e){if(turn===generation)err(e)}
}
async function detail(id){const turn=generation;status("Loading order…");try{const o=await api({action:"order_detail",order_id:id});if(turn!==generation)return;if(o?.order_id!==id)throw Error("Order not found.");const receipt=$("gwAccountReceipt");receipt.replaceChildren(node("p","Order #"+o.order_number+" · "+o.order_status+" · Payment: "+o.payment_status));for(const i of o.items||[]){const line=node("div","","gwAccountLine");line.append(node("strong",i.product_name),node("p",i.sku+" × "+i.quantity+" · "+money(i.line_total)));receipt.append(line)}receipt.append(node("div","Subtotal: "+money(o.subtotal)+" · Packaging: "+money(o.packaging_fee)+" · Delivery: "+money(o.delivery_fee)+" · Total: "+money(o.total),"gwAccountTotal"));$("gwAccountDetail").hidden=false;status("Order details loaded.")}catch(e){if(turn===generation)err(e)}}
async function open(){const turn=generation;try{const user=await call("/auth/v1/user");if(turn!==generation)return;if(!user?.id||!user.email_confirmed_at)throw Object.assign(Error("Confirm your email address before signing in."),{status:403});$("gwAccountIdentity").textContent=user.email;$("gwAccountLogin").hidden=true;$("gwAccountPrivate").hidden=false;await load()}catch(e){if(turn===generation)err(e)}}
async function signin(signup=false){if(busy)return;const form=$("gwAccountForm");if(!form.reportValidity())return;busy=true;const email=$("gwAccountEmail").value.trim(),password=$("gwAccountPassword").value;for(const b of form.querySelectorAll("button"))b.disabled=true;status(signup?"Creating your account…":"Signing in…");try{const data=await call(signup?"/auth/v1/signup":"/auth/v1/token?grant_type=password",{email,password},"");$("gwAccountPassword").value="";if(!data?.access_token){status("Check your email to confirm your account, then sign in.");return}sessionStorage.setItem(TOKEN,data.access_token);await open()}catch(e){status(e.message||"Account request failed.")}finally{busy=false;for(const b of form.querySelectorAll("button"))b.disabled=false}}
$("gwAccountForm").addEventListener("submit",e=>{e.preventDefault();signin()});$("gwAccountSignup").onclick=()=>signin(true);$("gwAccountRefresh").onclick=()=>load();$("gwAccountNext").onclick=()=>load(true);$("gwAccountClose").onclick=()=>{$("gwAccountDetail").hidden=true;$("gwAccountReceipt").replaceChildren()};$("gwAccountLogout").onclick=async()=>{const saved=token();signedOut("Signed out of this browser.");if(saved)try{await call("/auth/v1/logout",{},saved)}catch{}};if(token())open();
})();