const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const captions = {
  Mono0: 'Alex Chen, 76% remaining for five hours and 58% for the week',
  Mono1: 'Jules Park, 42% remaining for five hours and 85% for the week',
  Mono2: 'Morgan Lee, 93% remaining for five hours and 32% for the week',
  Classic0: 'Classic layout comparing three accounts',
  Classic1: 'Classic layout with Jules selected',
  Classic2: 'Classic layout with Morgan selected',
  Settings: 'Layout, appearance, density and auto-refresh settings'
};
function show(selector, name) {
  const img = $(selector);
  img.src = 'assets/' + name + '.png';
  img.alt = captions[name];
  img.height = name === 'Settings' ? 1088 : name.startsWith('Classic') ? 742 : name === 'Mono2' ? 676 : 592;
  if (!reduced.matches) img.animate([{opacity:.55},{opacity:1}], {duration:230});
}
function select(selector, onSelect) {
  const buttons = all(selector);
  buttons.forEach((button,i) => button.onclick = () => {
    buttons.forEach(b => b.setAttribute('aria-pressed', b === button));
    onSelect(i,button);
  });
}
let account = 0;
const hints = [
  'Select a name in the preview to switch accounts.',
  'Compare five-hour and weekly limits across accounts.',
  'Choose a layout, row spacing and refresh interval.'
];
select('.accounts button',i => {
  account = i;
  show('.live img','Mono'+i);
  $('.live .sr').textContent = $('.live img').alt;
});
select('.options button',i => {
  $('.accounts').hidden = i !== 0;
  $('.live').classList.toggle('light',i === 2);
  $('.live').classList.toggle('list',i === 1);
  show('.live img',['Mono'+account,'Classic'+account,'Settings'][i]);
  $('.hint').textContent = hints[i];
});
function menu(open) {
  $('nav').classList.toggle('open',open);
  $('.menu').setAttribute('aria-expanded',open);
}
$('.menu').onclick = () => menu(!$('nav').classList.contains('open'));
document.addEventListener('click',e => { if (!e.target.closest('.menu')) menu(false); });
document.addEventListener('keydown',e => {
  if (e.key === 'Escape' && $('nav').classList.contains('open')) {
    menu(false);
    $('.menu').focus();
  }
});
all('.get').forEach(b => b.onclick = () => $('#install').showModal());
all('dialog').forEach(d => {
  d.querySelector('.close').onclick = () => d.close();
  d.onclick = e => { if (e.target === d) d.close(); };
});
const slides = [
  ['Mono0','Read the dial','Alex has 76% left for the five-hour window and 58% for the week. The times below show when each resets.'],
  ['Mono1','Switch to Jules','Choose Jules in the account strip. With the switcher connected, the next Codex request uses Jules’s account.'],
  ['Classic1','Compare the whole list','Open Classic to compare remaining limits. Morgan has one banked reset available.'],
  ['Mono2','Check a banked reset','Switch to Morgan to see the reset option. Using a reset requires confirmation.']
];
let slide, timer, playing;
function playback(active) {
  clearTimeout(timer);
  playing = active;
  $('#pause').textContent = active ? 'Pause' : 'Play';
  if (active) timer = setTimeout(() => {
    if (slide === slides.length-1) playback(false);
    else display(slide+1,true);
  },5200);
}
function display(index, play) {
  slide = (index+slides.length)%slides.length;
  const [name,title,copy] = slides[slide];
  show('.film img',name);
  $('#tour h3').textContent = title;
  $('#tour p').textContent = copy;
  $('.controls span').textContent = (slide+1)+' / '+slides.length;
  playback(play);
}
$('#watch').onclick = () => {
  $('#tour').showModal();
  display(0,!reduced.matches);
};
$('#tour').onclose = () => playback(false);
$('#pause').onclick = () => {
  if (!playing && slide === slides.length-1) display(0,true);
  else playback(!playing);
};
$('#prev').onclick = () => display(slide-1,false);
$('#next').onclick = () => display(slide+1,false);
$('#tour').onkeydown = e => {
  if (e.key === 'ArrowLeft') display(slide-1,false);
  if (e.key === 'ArrowRight') display(slide+1,false);
};
