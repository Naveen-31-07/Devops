document.querySelectorAll('.cal td[data-date]').forEach(td => td.addEventListener('click', () => {
  const day = document.getElementById('day');
  if (day && !td.classList.contains('past')) { day.value = td.dataset.date; day.scrollIntoView({behavior: 'smooth', block: 'center'}); day.focus(); }
}));
const re = document.getElementById('recap'), cap = document.getElementById('cap');
if (re && cap) re.addEventListener('click', () => { cap.src = cap.src.split('?')[0] + '?v=' + Date.now(); });
