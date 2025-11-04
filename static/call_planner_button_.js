
document.addEventListener('DOMContentLoaded', function () {
  // avoid duplicates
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

  fab.addEventListener('mouseenter', () => fab.style.opacity = '0.9');
  fab.addEventListener('mouseleave', () => fab.style.opacity = '1');

  fab.addEventListener('click', function () {
    // Prefer the nicer UI if template exists, else fall back to JSON /calls
    window.open('/calls_ui', '_blank');
  });

  document.body.appendChild(fab);
});
