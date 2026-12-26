// Native audio and ordinary song links still work without this enhancement.
const audio = document.querySelector("audio");
if (audio) {
  const tracks = [...document.querySelectorAll("ol a")];
  const label = document.querySelector("#current");
  const search = document.querySelector("input");
  let current = tracks[0];
  current.setAttribute("aria-current", "true");

  function select(track) {
    current.removeAttribute("aria-current");
    current = track;
    current.setAttribute("aria-current", "true");
    label.href = track.href;
    label.textContent = track.textContent;
    document.querySelector(".cover-image").src = track.dataset.cover;
    audio.src = track.dataset.audio;
    audio.play().catch(() => {}); // The browser's native controls stay available.
  }

  function step(direction) {
    const start = tracks.indexOf(current);
    for (let i = 1; i <= tracks.length; i++) {
      const track = tracks[(start + i * direction + tracks.length) % tracks.length];
      if (!track.parentElement.hidden) {
        select(track);
        return;
      }
    }
  }

  document.querySelector("#previous").onclick = () => step(-1);
  document.querySelector("#next").onclick = () => step(1);
  audio.onended = () => step(1);
  search.oninput = () => {
    const query = search.value.trim().toLowerCase();
    for (const track of tracks) {
      track.parentElement.hidden = !track.textContent.toLowerCase().includes(query);
    }
  };
  document.querySelector("ol").onclick = event => {
    const track = event.target.closest("a");
    if (track && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      event.preventDefault();
      select(track);
    }
  };
  document.querySelector(".options").hidden = false;
}
