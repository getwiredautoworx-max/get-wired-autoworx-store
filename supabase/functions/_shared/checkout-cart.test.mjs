import test from 'node:test';
import assert from 'node:assert/strict';
import {canonicalCheckoutItems, joinDestination} from './checkout-cart.mjs';
const sku='GW-12345678';
test('duplicate SKU rows are aggregated and only server-required fields survive',()=>{
  assert.deepEqual(canonicalCheckoutItems([{sku,qty:2,price:1},{public_sku:' gw-12345678 ',quantity:'3',cost:1}]),[{public_sku:sku,quantity:5}]);
});
test('aggregate cap prevents duplicate rows bypassing the per-product limit',()=>{
  assert.throws(()=>canonicalCheckoutItems([{sku,qty:60},{sku,qty:40}]),/Combined quantity/);
  assert.deepEqual(canonicalCheckoutItems([{sku,qty:60},{sku,qty:39}]),[{public_sku:sku,quantity:99}]);
});
test('invalid and coercible quantities fail closed',()=>{
  for(const quantity of [true,false,[],{},'1e1','1.0',1.5,NaN,0,-1,100,undefined]) assert.throws(()=>canonicalCheckoutItems([{sku,quantity}]));
});
test('invalid cart shapes and SKU are rejected',()=>{
  for(const items of [null,[],[null],[[]],[{sku:'BAD',quantity:1}],Array(101).fill({sku,qty:1})]) assert.throws(()=>canonicalCheckoutItems(items));
});
test('canonical ordering is independent of cart entry order',()=>{
  const items=[{sku:'GW-87654321',qty:1},{sku,qty:2}];
  assert.deepEqual(canonicalCheckoutItems(items),canonicalCheckoutItems([...items].reverse()));
});
test('destination hash input cannot be ambiguous across address fields',()=>{
  assert.equal(joinDestination(['1 main st','durban','kwazulu-natal','4001']),'1 main st|durban|kwazulu-natal|4001');
  for(const fields of [['a|b','c','d','e'],['a','b|c','d','e'],['a','b','c']]) assert.throws(()=>joinDestination(fields));
});
