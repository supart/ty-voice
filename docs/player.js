const tracks = document.querySelectorAll('.track');
const error = document.querySelector('#error');

for (const track of tracks) {
  const audio = track.querySelector('audio');
  const button = track.querySelector('button');
  const name = track.querySelector('a').textContent;
  const wave = track.querySelector('.wave');
  const elapsed = wave.querySelector('img').cloneNode();
  wave.append(elapsed);
  let animation;

  function paint() {
    const percent = audio.duration ? audio.currentTime / audio.duration * 100 : 0;
    elapsed.style.clipPath = `inset(0 ${100 - percent}% 0 0)`;
    if (!audio.paused) animation = requestAnimationFrame(paint);
  }

  button.disabled = false;
  button.onclick = async () => {
    error.textContent = '';
    if (!audio.paused) return audio.pause();
    for (const other of document.querySelectorAll('audio')) {
      if (other !== audio) {
        other.pause();
        other.currentTime = 0;
      }
    }
    try {
      await audio.play();
    } catch (e) {
      if (e.name !== 'AbortError') error.textContent = '试听未能播放，点击音色名称可直接打开音频。';
    }
  };
  audio.onplay = () => {
    track.classList.add('playing');
    button.setAttribute('aria-label', `暂停${name}`);
    paint();
  };
  audio.onpause = () => {
    cancelAnimationFrame(animation);
    track.classList.remove('playing');
    button.setAttribute('aria-label', `播放${name}`);
    paint();
  };
  audio.onseeked = () => { if (audio.paused) paint(); };
  audio.onended = () => { audio.currentTime = 0; };
}

for (const button of document.querySelectorAll('.copy')) {
  const label = button.textContent;
  let reset;
  button.onclick = async () => {
    const content = document.getElementById(button.dataset.for);
    try {
      await navigator.clipboard.writeText(content.textContent);
      button.textContent = '已复制';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(content);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      button.textContent = '请手动复制';
    }
    clearTimeout(reset);
    reset = setTimeout(() => { button.textContent = label; }, 1800);
  };
}
