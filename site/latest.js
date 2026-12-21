// The page is built with the newest release of the time. When a newer one is out, say so here
// without waiting for the site to be built again. Offline or rate-limited: the built page stays.
fetch('https://api.github.com/repos/P6g9YHK6/GoogleFindMyToolsWebUi/releases/latest')
  .then(r => r.ok ? r.json() : Promise.reject())
  .then(release => {
    const version = release.tag_name.replace(/^v/, '');
    const shown = document.querySelector('.version');
    if (!shown || shown.textContent === version) return;
    for (const el of document.querySelectorAll('.version')) el.textContent = version;
    // The notes list what changed, one "- " line each under its heading; dependency bumps are left out
    const lines = (release.body || '').split(/^### /m).filter(part => !part.startsWith('Dependencies'))
      .flatMap(part => part.split('\n')).filter(line => line.startsWith('- '))
      .map(line => line.slice(2).trim()).map(text => text.charAt(0).toUpperCase() + text.slice(1));
    const list = document.getElementById('changes');
    if (!list || !lines.length) return;
    list.replaceChildren(...lines.map(text => Object.assign(document.createElement('li'), {textContent: text.replace(/\*\*/g, '')})));
  })
  .catch(() => {});
