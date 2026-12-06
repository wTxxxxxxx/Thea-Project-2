const byId = id => document.getElementById('chat-' + id);
let session;
let sessionIsOffline = false;
const turns = [];
async function request(path, data) {
  const response = await fetch(path, data ? {
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)
  } : undefined);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}
async function sendTurn(message) {
  if (!session) {
    const config = await request('/config');
    session = (await request('/start', {variant: 'chat'})).session_id;
    sessionIsOffline = !config.live;
  }
  try {
    return await request('/turn', {session_id: session, message});
  } catch (error) {
    if (error.message !== 'This conversation has expired. Start a new chat.') throw error;
    const config = await request('/config');
    if (!sessionIsOffline || config.live) {
      throw new Error('The server lost this session. Your message is still in the input box. Choose New chat to continue.');
    }

    byId('status').textContent = 'Reconnecting and restoring this conversation…';
    const restored = (await request('/start', {variant: 'chat'})).session_id;
    for (const turn of turns) {
      const result = await request('/turn', {session_id: restored, message: turn.message});
      if (JSON.stringify(result) !== JSON.stringify(turn.result)) {
        throw new Error('The demo changed and could not restore this conversation. Your message is still in the input box. Choose New chat to continue.');
      }
    }
    session = restored;
    return request('/turn', {session_id: session, message});
  }
}

function show(role, text, source, citations = []) {
  const box = document.createElement('div');
  box.className = 'bubble ' + role;
  const tag = document.createElement('strong');
  tag.textContent = role === 'buyer' ? 'You' : 'Assistant';
  const content = document.createElement('p');
  const characters = Array.from(text);
  let cursor = 0;
  const links = citations.filter(citation => citation.url.startsWith('https://'));
  function citationLink(citation) {
    const link = document.createElement('a');
    link.href = citation.url;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = citation.title;
    return link;
  }
  const inline = links.filter(citation =>
    Number.isInteger(citation.index) && citation.index >= 0 && citation.index <= characters.length
  ).sort((left, right) => left.index - right.index);
  for (const citation of inline) {
    content.append(characters.slice(cursor, citation.index).join(''), ' ', citationLink(citation));
    cursor = citation.index;
  }
  content.append(characters.slice(cursor).join(''));
  for (const citation of links) {
    if (!inline.includes(citation)) content.append(document.createElement('br'), citationLink(citation));
  }
  box.append(tag, content);
  if (source) {
    const link = document.createElement('a');
    link.href = source;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    link.textContent = 'Search for alternatives ↗';
    box.append(link);
  }
  byId('chat').append(box);
  byId('chat').scrollTop = byId('chat').scrollHeight;
}
byId('form').addEventListener('submit', async event => {
  event.preventDefault();
  const text = byId('message').value.trim();
  if (!text || byId('send').disabled) return;
  byId('send').disabled = byId('reset').disabled = true;
  byId('status').textContent = 'Checking your request…';
  try {
    const result = await sendTurn(text);
    turns.push({message: text, result});
    show('buyer', text);
    show('assistant', result.reply, result.search_url, result.sources);
    byId('action').textContent = 'Action: ' + ({history:'Order history',forecast:'Order forecast',source:'Cost alert and sourcing',
      preview:'Preview',commit:'Confirmed change',quote:'Quote comparison',demand:'Demand change',clarify:'Clarification',
      supplier_price:'Supplier price details',price_preview:'Supplier price preview',market:'Supplier prices and reviews'}[result.action] || result.action);
    const details = {confirmed: result.confirmed};
    if (result.forecast) details.forecast = result.forecast;
    if (result.demand_preview) details.demandPreview = result.demand_preview;
    if (result.triggered !== undefined) details.costAlert = result.triggered;
    if (result.missing) details.missingDetails = result.missing;
    if (result.scenario) details.priceScenario = result.scenario;
    if (result.market_requirements) details.marketRequirements = result.market_requirements;
    byId('state').textContent = JSON.stringify(details, null, 2);
    byId('message').value = '';
    byId('status').textContent = '';
  } catch (error) {
    byId('status').textContent = error.message;
  } finally {
    byId('send').disabled = byId('reset').disabled = false;
    byId('message').focus();
  }
});
byId('market-example').addEventListener('click', () => {
  const message = byId('message');
  message.value = 'Compare supplier prices and customer reviews for 30% recycled US letter copy paper, 5,000 sheets.';
  message.focus();
});
byId('reset').addEventListener('click', () => {
  session = null;
  sessionIsOffline = false;
  turns.length = 0;
  for (const id of ['chat','state','status']) byId(id).replaceChildren();
  byId('action').textContent = 'Waiting for a request';
  byId('message').focus();
});
request('/config').then(config => {
  byId('mode').textContent = config.live ? 'GPT-assisted chat · ' + config.model : 'Offline demo · GPT is not connected';
}).catch(error => {byId('mode').textContent = error.message;});
