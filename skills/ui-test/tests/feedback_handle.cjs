'use strict';
// Match JSHandle.evaluate for both no-argument reads and stop options.
function feedbackHandle(monitor) {
  return {evaluate:async(fn,arg)=>fn(monitor,arg),dispose:async()=>{}};
}
module.exports={feedbackHandle};
