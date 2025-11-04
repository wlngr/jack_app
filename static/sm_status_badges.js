// sm_status_badges.js
(function(global){
  function parseDate(input){
    if(!input) return null;
    if (input instanceof Date) return input;
    const s = String(input).trim();
    if(!s) return null;
    const d1 = new Date(s);
    if(!isNaN(d1)) return new Date(d1.getFullYear(), d1.getMonth(), d1.getDate());
    const m = s.match(/^(\d{1,2})[\/\-\.](\d{1,2})[\/\-\.](\d{2,4})$/);
    if(m){
      let a = parseInt(m[1],10), b = parseInt(m[2],10), y = parseInt(m[3],10);
      if(y < 100) y += 2000;
      if(a > 12) return new Date(y, b-1, a);
      return new Date(y, a-1, b);
    }
    return null;
  }
  function startOfDay(d){ return new Date(d.getFullYear(), d.getMonth(), d.getDate()); }
  function plannerStatus(nextCall){
    const today = startOfDay(new Date());
    const d = parseDate(nextCall);
    if(!d) return {color:'grey', label:'No Next Call'};
    const diffDays = Math.floor((startOfDay(d) - today) / (1000*60*60*24));
    if(diffDays > 3) return {color:'green', label:'OK'};
    if(diffDays >= -1 && diffDays <= 2) return {color:'yellow', label:'Attention'};
    if(diffDays < 0) return {color:'red', label:'Overdue'};
    return {color:'yellow', label:'Attention'};
  }
  function renderDot(status){
    const map = {green:'status-dot green', yellow:'status-dot yellow', red:'status-dot red', grey:'status-dot grey'};
    return `<span class="${map[status.color] || 'status-dot grey'}" title="${status.label}"></span>`;
  }
  global.SMStatus = { plannerStatus, renderDot };
})(window);
