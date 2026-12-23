'use strict';
// Pair rows by stable ID. A rename may leave other, distinguishable records behind.
const {isDeepStrictEqual:equal}=require('node:util');
const text=v=>typeof v==='string' && !!v.trim();
function paired(q){
  return Array.isArray(q?.ids)&&Array.isArray(q.rows)&&q.ids.length===q.rows.length&&
    q.ids.every(text)&&new Set(q.ids).size===q.ids.length;
}
function validPeers(q,id,prior,expected){
  return text(id)&&text(prior)&&paired(q)&&q.complete===true&&q.title===prior&&
    !q.ids.includes(id)&&q.rows.every(row=>row?.title===prior&&
      ['source','type','region','published'].every(key=>text(row[key]))&&
      ['source','type','region'].some(key=>text(expected[key])&&row[key]!==expected[key]));
}
function samePeers(before,after){
  if(!paired(before)||!paired(after)||before.ids.length!==after.ids.length)return false;
  const rows=new Map(before.ids.map((id,i)=>[id,before.rows[i]]));
  return after.ids.every((id,i)=>rows.has(id)&&equal(rows.get(id),after.rows[i]));
}
module.exports={validPeers,samePeers};
