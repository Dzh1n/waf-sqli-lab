document.addEventListener('DOMContentLoaded', function () {
  var blocks = document.querySelectorAll('.tab-content > div');
  blocks.forEach(function (block) { block.style.display = 'none'; });
  var signup = document.getElementById('signup');
  if (signup) signup.style.display = 'block';

  document.querySelectorAll('.form input, .form textarea').forEach(function (field) {
    var label = field.previousElementSibling;
    if (!label || label.tagName !== 'LABEL') return;

    var filled = function () { return field.value !== ''; };

    field.addEventListener('keyup', function () {
      label.classList.toggle('active', filled());
      label.classList.toggle('highlight', filled());
    });
    field.addEventListener('blur', function () {
      label.classList.toggle('active', filled());
      label.classList.remove('highlight');
    });
    field.addEventListener('focus', function () {
      label.classList.toggle('highlight', filled());
    });
  });

  document.querySelectorAll('.tab a').forEach(function (link) {
    link.addEventListener('click', function (e) {
      e.preventDefault();

      var tabs = link.closest('.tab-group');
      tabs.querySelectorAll('.tab').forEach(function (tab) { tab.classList.remove('active'); });
      link.parentElement.classList.add('active');

      blocks.forEach(function (block) { block.style.display = 'none'; });
      var target = document.querySelector(link.getAttribute('href'));
      if (target) target.style.display = 'block';
    });
  });
});
