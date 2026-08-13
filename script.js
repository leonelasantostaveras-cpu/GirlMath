const dateLabel = document.getElementById('today-badge');
const currentDate = new Date();
const formattedDate = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric' }).format(currentDate);

if (dateLabel) {
  dateLabel.textContent = formattedDate;
}

const navItems = document.querySelectorAll('.nav-item');
navItems.forEach((item) => {
  item.addEventListener('click', () => {
    navItems.forEach((nav) => nav.classList.remove('active'));
    item.classList.add('active');
  });
});
