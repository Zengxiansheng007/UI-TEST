'use strict';
const {isDeepStrictEqual:equal}=require('node:util');

// Compare the JSON representation that will be rechecked by case_results.py.
// undefined means no defensible assertion, not a failed business check.
function kind(value) {
  if (Array.isArray(value)) return 'array';
  if (Number.isInteger(value)) return 'integer';
  return typeof value;
}

function comparable(a,b) {
  // Python treats nested booleans as 0/1. Do not certify that coercion.
  if (typeof a==='boolean' && typeof b==='number' || typeof b==='boolean' && typeof a==='number') return false;
  if (Array.isArray(a) && Array.isArray(b)) return a.every((item,i)=>comparable(item,b[i]));
  if (a && b && typeof a==='object' && typeof b==='object' && !Array.isArray(a) && !Array.isArray(b))
    return Object.keys(a).every(k=>!Object.hasOwn(b,k) || comparable(a[k],b[k]));
  return true;
}

function order(a,b) {
  if (Array.isArray(a) && Array.isArray(b)) {
    for (let i=0;i<Math.min(a.length,b.length);i++)
      if (!equal(a[i],b[i])) return order(a[i],b[i]);
    return a.length-b.length;
  }
  if (typeof a!==typeof b) return;
  if (typeof a==='string') return Buffer.compare(Buffer.from(a),Buffer.from(b));
  if (typeof a==='number' || typeof a==='boolean') return a===b?0:a<b?-1:1;
}

function compareResult(actual,expected,compare='equal') {
  if (actual==null || expected==null) return;
  if (kind(actual)!==kind(expected)) return false;
  if (compare==='contains') {
    if (typeof actual==='string') return actual.includes(expected);
    if (Array.isArray(actual) && actual.every(item=>comparable(item,expected)))
      return actual.some(item=>equal(item,expected));
    return;
  }
  if (!comparable(actual,expected)) return;
  if (compare==='equal') return equal(actual,expected);
  if (compare==='at-least' || compare==='at-most') {
    const diff=order(actual,expected);
    if (diff!==undefined) return compare==='at-least'?diff>=0:diff<=0;
  }
}
module.exports={compareResult};
