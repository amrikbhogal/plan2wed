(() => {
  const root = document.querySelector('.wedding-assistant');
  if (!root || !globalThis.Plan2WedHelp) return;
  const library = globalThis.Plan2WedHelp;
  let currentTopic = null;
  const followups = root.querySelector('.assistant-followups');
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
    if (show) { followups.hidden = true; currentTopic = null; }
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
  function showFollowups(topic) {
    currentTopic = topic;
    followups.replaceChildren();
    library.answers.filter(answer => answer.category === topic.dataset.topic).forEach(answer => {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'status-select';
      button.textContent = answer.title;
      button.addEventListener('click', () => {
        respond(answer.title, topic, answer);
        question.focus();
      });
      followups.append(button);
    });
    followups.hidden = false;
  }
  function respond(message, topic, specific) {
    addMessage('user', message);
    if (topic) {
      const content = specific ? specific.text : topic.dataset.answer;
      addMessage('assistant', content, topic);
      showTopics(false);
      currentTopic = topic;
      if (specific) followups.hidden = true;
      else showFollowups(topic);
    } else {
      addMessage('assistant', 'I couldn’t find a specific answer to that question. Choose a topic below to see the questions I can help with. I cannot check your saved wedding records.');
      showTopics(true);
    }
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
    respond(topic.textContent, topic);
    question.focus();
  }));
  form.addEventListener('submit', event => {
    event.preventDefault();
    const message = question.value.trim();
    if (!message) { status.textContent = 'Enter a question or choose a topic.'; return; }
    const specific = library.match(message);
    let topic = specific ? topics.find(topic => topic.dataset.topic === specific.category) : null;
    let answer = specific;
    if (!topic) {
      // Only infer a category from its own vocabulary, never from generic verbs.
      const words = new Set(message.toLowerCase().match(/[a-z]+/g) || []);
      const vocabulary = {
        guests: 'guest guests rsvp rsvps invite invitations contacts csv',
        seating: 'seat seats seating seated unseated table tables',
        exports: 'export exports pdf print printing download',
        wedding: 'wedding bride groom couple reception',
        budget: 'budget spending spent pending remaining money',
        events: 'event events timeline ceremony ceremonies',
        shopping: 'shopping item items purchased bought supplier suppliers',
        venues: 'venue venues directory',
        profile: 'profile password passwords login account member'
      };
      const matches = topics.filter(topic => vocabulary[topic.dataset.topic].split(' ').some(word => words.has(word)));
      if (matches.length === 1) topic = matches[0];
      else if (!matches.length && currentTopic) topic = currentTopic;
      if (topic) answer = library.match(message, topic.dataset.topic);
    }
    respond(message, topic, answer);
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
