(() => {
  const root = document.querySelector('.wedding-assistant');
  if (!root) return;
  const panel = root.querySelector('.assistant-panel');
  const launch = root.querySelector('.assistant-launch');
  const form = root.querySelector('form');
  const question = root.querySelector('textarea');
  const log = root.querySelector('.assistant-log');
  const status = root.querySelector('.assistant-status');
  const topicList = root.querySelector('.assistant-prompts');
  const back = root.querySelector('.assistant-back');
  function showTopics(show) {
    topicList.hidden = !show;
    back.hidden = show;
  }
  back.addEventListener('click', () => {
    showTopics(true);
    topicList.querySelector('button').focus();
  });
  const topics = [...root.querySelectorAll('.assistant-prompts button')];
  function addMessage(role, content, topic) {
    const message = document.createElement('div');
    message.className = 'assistant-message';
    message.dataset.role = role;
    const label = document.createElement('strong');
    label.textContent = role === 'user' ? 'You' : 'Plan2Wed help';
    message.append(label, document.createTextNode(content));
    if (topic) {
      const link = document.createElement('a');
      link.href = topic.dataset.url;
      link.textContent = 'Open ' + topic.textContent.toLowerCase();
      // Some help topics lead to the account page where an event must be selected.
      if (['Tables and seating', 'Export a table plan', 'Wedding details'].includes(topic.textContent)) {
        link.textContent = 'Open My account';
      }
      message.append(document.createElement('br'), link);
    }
    log.append(message);
    // Bound the in-page conversation without persisting personal questions.
    while (log.children.length > 40) log.firstElementChild.remove();
    log.scrollTop = log.scrollHeight;
  }
  function welcome() {
    addMessage('assistant', 'Hello! I can help you use Plan2Wed. Choose a topic below, or ask about guests, seating, budgets, events, shopping or venues.');
  }
  function answer(message, topic) {
    addMessage('user', message);
    if (topic) addMessage('assistant', topic.dataset.answer, topic);
    else addMessage('assistant', 'I couldn’t match that question to a help topic. Please choose one of the topics below. I can explain how to use the app, but cannot check your saved plans or answer general wedding questions.');
    showTopics(!topic);
    status.textContent = '';
  }
  function close() {
    panel.hidden = true;
    launch.setAttribute('aria-expanded', 'false');
    launch.focus();
  }
  launch.hidden = false;
  launch.addEventListener('click', () => {
    if (!panel.hidden) { close(); return; }
    panel.hidden = false;
    launch.setAttribute('aria-expanded', 'true');
    if (!log.children.length) welcome();
    question.focus();
  });
  root.querySelector('.assistant-close').addEventListener('click', close);
  root.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !panel.hidden) close();
  });
  topics.forEach(topic => topic.addEventListener('click', () => {
    answer(topic.textContent, topic);
    question.focus();
  }));
  form.addEventListener('submit', event => {
    event.preventDefault();
    const message = question.value.trim();
    if (!message) { status.textContent = 'Enter a question or choose a topic.'; return; }
    const words = new Set(message.toLowerCase().match(/[a-z]+/g) || []);
    const matches = topics.map(topic => ({
      topic, score: topic.dataset.keywords.split(' ').filter(word => words.has(word))
        .reduce((score, word) => score + (['export', 'pdf', 'print', 'printing', 'download', 'password', 'csv'].includes(word) ? 3 : 1), 0)
    })).filter(match => match.score > 0).sort((a, b) => b.score - a.score);
    answer(message, matches[0]?.topic);
    question.value = '';
    question.focus();
  });
  root.querySelector('.assistant-clear').addEventListener('click', () => {
    log.replaceChildren();
    showTopics(true);
    welcome();
    question.value = '';
    status.textContent = 'New chat started.';
    question.focus();
  });
})();
