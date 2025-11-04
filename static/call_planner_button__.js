
document.addEventListener('DOMContentLoaded', function () {
  if (document.getElementById('call-planner-fab')) return;
  const fab = document.createElement('button');
  fab.id = 'call-planner-fab';
  fab.type = 'button';
  fab.textContent = '📞 Call Planner';
  Object.assign(fab.style, {
    position: 'fixed',
    right: '20px',
    bottom: '20px',
    zIndex: '9999',
    padding: '10px 14px',
    borderRadius: '999px',
    border: 'none',
    boxShadow: '0 6px 16px rgba(0,0,0,0.15)',
    fontSize: '14px',
    cursor: 'pointer',
    background: '#2563eb',
    color: '#fff',
  });
  fab.addEventListener('click', function () {
    window.open('/calls_ui', '_blank'); // abre nova aba
  });
  document.body.appendChild(fab);
});
