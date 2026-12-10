import assert from 'node:assert/strict';
import test from 'node:test';
import {captureAcceptance,assertPayableAcceptance} from '../supabase/functions/_shared/checkout-policy-acceptance.mjs';
function exercise(api,assert,test){
 const {captureAcceptance,assertPayableAcceptance}=api;
 const now="2026-12-10T12:00:00Z",later="2026-12-10T12:10:00Z";
 const context={customerId:"customer-1",quoteId:"quote-1",revision:2,checkoutHash:"a".repeat(64),termsHash:"b".repeat(64),returnsHash:"c".repeat(64),noticeHash:"d".repeat(64),amountCents:153500,currency:"ZAR",expiresAt:"2026-12-17T12:00:00Z"};
 const base={context,presentation:{...context},acknowledgements:{terms:true,returns:true},now};
 const capture=(patch={})=>captureAcceptance({...base,...patch});
 const valid=capture();
 const pay=(patch={})=>assertPayableAcceptance({context,record:valid,now:later,...patch});
 test("both explicit acknowledgements produce server-timestamped record",()=>{assert.equal(valid.termsAccepted,true);assert.equal(valid.returnsAccepted,true);assert.equal(valid.acceptedAt,"2026-12-10T12:00:00.000Z");assert.equal(pay(),true)});
 for(const [name,ack] of [["missing terms",{returns:true}],["missing returns",{terms:true}],["both unchecked",{terms:false,returns:false}],["string truthy",{terms:"true",returns:true}],["number truthy",{terms:true,returns:1}],["missing object",null]])test(name,()=>assert.throws(()=>capture({acknowledgements:ack}),/BOTH_POLICIES_REQUIRED/));
 for(const [k,v] of [["customerId","customer-2"],["quoteId","quote-2"],["revision",3],["checkoutHash","e".repeat(64)],["termsHash","e".repeat(64)],["returnsHash","e".repeat(64)],["noticeHash","e".repeat(64)],["amountCents",1],["expiresAt","2026-12-18T12:00:00Z"]]){
  test("stale presentation "+k,()=>assert.throws(()=>capture({presentation:{...context,[k]:v}}),/ACCEPTANCE_CONTEXT_CHANGED/));
  test("payment binding "+k,()=>assert.throws(()=>pay({context:{...context,[k]:v}}),/ACCEPTANCE_CONTEXT_CHANGED/));
 }
 test("missing record rejected",()=>assert.throws(()=>pay({record:null}),/MISSING_POLICY_ACCEPTANCE/));
 test("forged record missing acknowledgement rejected",()=>assert.throws(()=>pay({record:{...valid,returnsAccepted:false}}),/BOTH_POLICIES_REQUIRED/));
 test("expired quote cannot be accepted",()=>assert.throws(()=>capture({now:context.expiresAt}),/QUOTE_EXPIRED/));
 test("expired quote cannot be paid",()=>assert.throws(()=>pay({now:context.expiresAt}),/QUOTE_EXPIRED/));
 test("future acceptance rejected",()=>assert.throws(()=>pay({record:{...valid,acceptedAt:"2026-12-11T12:00:00Z"}}),/ACCEPTANCE_FROM_FUTURE/));
 test("invalid hash rejected",()=>assert.throws(()=>capture({context:{...context,termsHash:"fake"}}),/INVALID_CONTEXT_HASH/));
 test("invalid amount rejected",()=>assert.throws(()=>capture({context:{...context,amountCents:0}}),/INVALID_CONTEXT/));
 test("invalid currency rejected",()=>assert.throws(()=>capture({context:{...context,currency:"USD"}}),/INVALID_CONTEXT/));
 test("untrusted client timestamp ignored",()=>assert.equal(capture({presentation:{...context,acceptedAt:"1900-01-01T00:00:00Z"}}).acceptedAt,valid.acceptedAt));
 test("missing notice snapshot rejected",()=>{const p={...context};delete p.noticeHash;assert.throws(()=>capture({presentation:p}),/ACCEPTANCE_CONTEXT_CHANGED/)});
 test("record is immutable",()=>assert.equal(Object.isFrozen(valid),true));
}
exercise({captureAcceptance,assertPayableAcceptance},assert,test);
