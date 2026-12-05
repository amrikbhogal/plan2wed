const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const staticRoot = path.join(__dirname, '../static/planner');
require(path.join(staticRoot, 'help-answers.js'));

test('Common questions choose a specific answer, with safe fallback for ambiguity', () => {
  const cases = {
    'How do I add a guest?': 'Add a guest',
    'Can I import my guest list?': 'Import a CSV',
    'How do I upload contacts?': 'Import a CSV',
    'How do I invite people?': 'Add a guest',
    'How do I change an RSVP?': 'Change an RSVP',
    'How do I edit a guest email?': 'Edit guest details',
    'Who has not replied yet?': 'Check outstanding RSVPs',
    'How do I add a table?': 'Add a table',
    'How do I email my table plan?': 'Email a table plan',
    'How do I download a table plan PDF?': 'Download or print a table plan',
    'How do I update my budget?': 'Set the wedding budget',
    'How do I assign a venue to an event?': 'Assign a venue to an event',
    'How do I reset my account password?': 'Reset a password',
    'How do I mark an item purchased?': 'Mark an item purchased',
  };
  for (const [question, title] of Object.entries(cases)) {
    assert.equal(Plan2WedHelp.match(question)?.title, title, question);
  }
  assert.equal(Plan2WedHelp.match('What is the weather?'), null);
  assert.equal(Plan2WedHelp.match('How do I upload a receipt?'), null);
  assert.equal(Plan2WedHelp.match('add'), null);
  assert.equal(Plan2WedHelp.match('add guest and table'), null);
});

test('Topic follow-ups, typed answers, back and new chat preserve the detail view', () => {
  class Element {
    constructor() { this.children = []; this.dataset = {}; this.handlers = {}; this.value = ''; this.hidden = false; }
    append(...items) { this.children.push(...items); }
    addEventListener(event, fn) { this.handlers[event] = fn; }
    setAttribute() {}
    focus() { this.focused = true; }
    replaceChildren() { this.children = []; }
  }
  const selectors = ['.assistant-panel', '.assistant-launch', 'form', 'textarea', '.assistant-log', '.assistant-status', '.assistant-prompts', '.assistant-followups', '.assistant-back', '.assistant-close', '.assistant-clear'];
  const els = Object.fromEntries(selectors.map(selector => [selector, new Element()]));
  const html = fs.readFileSync(path.join(__dirname, '../templates/planner/includes/assistant.html'), 'utf8');
  const topics = [...html.matchAll(/data-topic="([^"]+)" data-keywords="[^"]*" data-answer="([^"]+)" data-url="[^"]*">([^<]+)<\/button>/g)].map(match => {
    const topic = new Element();
    topic.dataset = {topic: match[1], answer: match[2], url: '/safe-link/'};
    topic.textContent = match[3];
    return topic;
  });
  assert.equal(topics.length, 9);
  const root = new Element();
  root.querySelector = selector => els[selector];
  root.querySelectorAll = () => topics;
  els['.assistant-prompts'].querySelector = () => topics[0];
  const document = {querySelector: () => root, createElement: () => new Element(), createTextNode: text => ({textContent: text})};
  vm.runInNewContext(fs.readFileSync(path.join(staticRoot, 'assistant.js'), 'utf8'), {document, Plan2WedHelp});
  topics[0].handlers.click();
  assert.equal(els['.assistant-prompts'].hidden, true);
  assert.equal(els['.assistant-followups'].hidden, false);
  const csv = els['.assistant-followups'].children.find(button => button.textContent === 'Import a CSV');
  csv.handlers.click();
  assert.equal(els['.assistant-followups'].hidden, true);
  assert.match(els['.assistant-log'].children.at(-1).children[1].textContent, /UTF-8 CSV/);
  els['.assistant-back'].handlers.click();
  assert.equal(els['.assistant-prompts'].hidden, false);
  els.textarea.value = 'How do I reset my password?';
  els.form.handlers.submit({preventDefault() {}});
  assert.match(els['.assistant-log'].children.at(-1).children[1].textContent, /reset email/);
  assert.equal(els['.assistant-prompts'].hidden, true);
  assert.equal(els['.assistant-followups'].hidden, true);
  els['.assistant-clear'].handlers.click();
  assert.equal(els['.assistant-prompts'].hidden, false);
  assert.equal(els['.assistant-log'].children.length, 1);
  els.textarea.value = '<img src=x onerror=alert(1)>';
  els.form.handlers.submit({preventDefault() {}});
  assert.equal(els['.assistant-prompts'].hidden, false);
  assert.equal(els['.assistant-log'].children.at(-2).children[1].textContent, '<img src=x onerror=alert(1)>');
});
