const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');
const template = fs.readFileSync(path.join(__dirname, '..', 'template.html'), 'utf8');
const data = {
  updated: new Date().toISOString(), today: '2026-01-16', zone: 'test', errors: 0, warnings: 0,
  rows: [
    { day: '2026-01-15', model: 'model-a', total: 110, input: 100, cached: 60, output: 10, reasoning: 3, sessions: 1 },
    { day: '2026-01-15', model: 'model-b', total: 35, input: 30, cached: 20, output: 5, reasoning: 1, sessions: 1 },
    { day: '2026-01-16', model: 'model-a', total: 22, input: 20, cached: 10, output: 2, reasoning: 0, sessions: 1 }
  ]
};
class Element {
  constructor() {
    this.value = ''; this.textContent = ''; this.children = []; this.style = {};
    this.dataset = {}; this.events = {}; this.classList = { add() {} };
    this.clientWidth = 320; this.scrollLeft = 0;
  }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  addEventListener(name, fn) { this.events[name] = fn; }
  setAttribute(name, value) { this[name] = value; }
  focus() {}
}
const elements = new Map();
const get = id => {
  if (!elements.has(id)) elements.set(id, new Element());
  return elements.get(id);
};
get('usageData').textContent = JSON.stringify(data);
const quick = ['7', '30', 'all'].map(range => {
  const el = new Element(); el.dataset.range = range; return el;
});
const document = {
  getElementById: get, createElement: () => new Element(),
  createTextNode: text => ({ textContent: text }),
  querySelectorAll: selector => selector === '[data-range]' ? quick : []
};
const storage = () => ({ getItem() { return null; }, setItem() {} });
const context = vm.createContext({
  document, localStorage: storage(), sessionStorage: storage(), location: { reload() {} },
  setInterval() {}, setTimeout() {}, Blob, URL
});
vm.runInContext(template.match(/<script>([\s\S]*?)<\/script>/)[1], context);
get('chartDate').value = '2026-01-15'; get('chartDate').events.change();
const model = get('dayModels').children[0];
model.events.click();
assert.equal(get('dayStats').children[0].children[1].textContent, '110');
get('allDayModels').onclick();
assert.equal(get('dayStats').children[0].children[1].textContent, '145');
quick[1].onclick();
assert.equal(vm.runInContext('chartCount', context), 30);
assert(get('bars').children.length < 30);
console.log('Dashboard interaction tests passed.');
