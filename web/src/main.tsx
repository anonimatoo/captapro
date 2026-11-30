import { useEffect, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Activity, ArrowDown, ArrowRight, Building2, ChartNoAxesColumn, CircleHelp, Crosshair,
  Copy, Database, FileDown, Gem, House, LayoutList, LogOut, MapPin, Menu, Plus, Search,
  Settings, ShieldCheck, Star, UploadCloud, Users, X,
} from 'lucide-react';
import './style.css';
import states from './states.json';

type Filters = Record<string, string>;
type Listing = {
  id: number; title: string; city: string; state: string; neighborhood: string; kind: string;
  purpose: string; price: number; effective: string; score: number; description: string;
  source: string; evidence: string; url: string; favorite: number; stage: string;
  prices?: { id: number; previous: number; current: number; created: string }[];
  reviews?: { id: number; category: string; evidence: string; identity_evidence: string; title_evidence: string }[];
};
type Dashboard = {
  cities: { city: string; state: string; total: number }[];
  days: { day: string; total: number }[];
  counts: Record<string, number>; options: Record<string, string[]>;
  reductions: number; duplicates: number; today: number; latest: string | null;
};
type ImportRun = { id: number; source: string; permission: string; inserted: number; updated: number; created: string };
const money = (cents: number) => (cents / 100).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const date = (value: string) => new Date(value.replace(' ', 'T') + 'Z').toLocaleString('pt-BR');
const number = (value: number) => value.toLocaleString('pt-BR');
const categories: Record<string, string> = {
  PROPRIETARIO_DECLARADO: 'Proprietário declarado', PROPRIETARIO_PROVAVEL: 'Provável proprietário',
  PROPRIETARIO_VERIFICADO: 'Proprietário verificado', CORRETOR: 'Corretor', IMOBILIARIA: 'Imobiliária',
  INTERMEDIARIO: 'Intermediário', INDETERMINADO: 'Indeterminado', AGUARDANDO_REVISAO: 'Aguardando revisão',
};
const menu = [
  ['Início', House], ['Captação', Crosshair], ['Proprietários', Users], ['Anúncios', LayoutList],
  ['Duplicados', Copy], ['Oportunidades', Gem], ['Favoritos', Star], ['Carteira', Building2],
  ['Agendamentos', Activity], ['Treinamento', ShieldCheck], ['Mapa', MapPin], ['Relatórios', ChartNoAxesColumn], ['Configurações', Settings],
] as const;
type Page = typeof menu[number][0];
const defaults: Partial<Record<Page, Filters>> = {
  Proprietários: { category: 'owners' }, Oportunidades: { category: 'owners', days: '1' },
  Duplicados: { duplicates: 'true' }, Favoritos: { favorite: 'true' }, Carteira: { portfolio: 'true' },
};
const colors = ['#27b9fd', '#22ded5', '#8d7bf9', '#56e99a', '#9eafc8'];

class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) { super(message); this.status = status; }
}
async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch('/api/' + path, {
    method, headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await response.json();
  if (!response.ok) throw new ApiError(typeof data.detail === 'string' ? data.detail : 'Pedido inválido. Confira os campos.', response.status);
  return data;
}

function App() {
  const [ready, setReady] = useState<boolean>();
  const [signed, setSigned] = useState(false);
  const [page, setPage] = useState<Page>('Início');
  const [nav, setNav] = useState(false);
  const [filters, setFilters] = useState<Filters>({});
  const [search, setSearch] = useState('');
  const [offset, setOffset] = useState(0);
  const [items, setItems] = useState<Listing[]>([]);
  const [total, setTotal] = useState(0);
  const [dashboard, setDashboard] = useState<Dashboard>();
  const [runs, setRuns] = useState<ImportRun[]>([]);
  const [municipalities, setMunicipalities] = useState<Record<string, string[]>>({});
  const [detail, setDetail] = useState<Listing>();
  const [reviewCategory, setReviewCategory] = useState('INDETERMINADO');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [revision, setRevision] = useState(0);
  const params = new URLSearchParams(Object.entries({ ...defaults[page], ...filters }).filter(([, value]) => value !== '')).toString();
  const home = page === 'Início';
  const showTable = !['Captação', 'Configurações', 'Agendamentos', 'Treinamento'].includes(page);

  function fail(err: unknown) {
    if (err instanceof ApiError && err.status === 401) setSigned(false);
    setError(err instanceof Error ? err.message : 'Não foi possível concluir o pedido.');
  }

  useEffect(() => {
    api<{ required: boolean }>('setup').then(result => {
      setReady(result.required);
      if (!result.required) {
        api<Dashboard>('dashboard').then(data => { setDashboard(data); setSigned(true); }).catch(err => {
          if (!(err instanceof ApiError && err.status === 401)) fail(err);
        });
      }
    }).catch(fail);
    fetch('/brasil.json').then(res => res.ok ? res.json() : {}).then(setMunicipalities).catch(() => {});
  }, []);

  useEffect(() => {
    if (!signed) return;
    let current = true;
    api<Dashboard>('dashboard').then(data => { if (current) setDashboard(data); }).catch(err => { if (current) fail(err); });
    if (page === 'Captação') {
      api<ImportRun[]>('imports').then(data => { if (current) setRuns(data); }).catch(err => { if (current) fail(err); });
    }
    return () => { current = false; };
  }, [signed, revision, page]);

  useEffect(() => {
    if (!signed || !showTable) return;
    let current = true;
    setLoading(true);
    api<{ items: Listing[]; total: number }>(`listings?${params}&limit=20&offset=${offset}`).then(data => {
      if (current) { setItems(data.items); setTotal(data.total); }
    }).catch(err => { if (current) fail(err); }).finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [signed, params, showTable, offset, revision]);

  function go(next: Page, additional: Filters = {}) {
    setPage(next); setFilters(additional); setSearch(additional.q || '');
    setOffset(0); setError(''); setNotice(''); setNav(false);
  }

  function filter(key: string, value: string) {
    setOffset(0);
    setFilters(previous => ({
      ...previous, [key]: value, ...(key === 'state' ? { city: '', neighborhood: '' } : {}),
    }));
  }

  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const password = new FormData(event.currentTarget).get('password');
    setBusy(true); setError('');
    try {
      await api(ready ? 'setup' : 'login', 'POST', { password });
      setReady(false); setSigned(true);
    } catch (err) { fail(err); } finally { setBusy(false); }
  }

  async function ingest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const file = data.get('file');
    if (!(file instanceof File) || !file.size || file.size > 2_000_000) {
      setError('Selecione um arquivo de até 2 MB.'); return;
    }
    setBusy(true); setError(''); setNotice('');
    try {
      const result = await api<{ inserted: number; updated: number }>('imports', 'POST', {
        content: new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer()),
        source: data.get('source'), permission: data.get('permission'),
        format: /\.html?$/i.test(file.name) ? 'html' : 'csv', purpose: data.get('purpose'),
      });
      setNotice(`${number(result.inserted)} novos anúncios e ${number(result.updated)} registros atualizados.`);
      setRevision(value => value + 1); form.reset();
    } catch (err) { fail(err); } finally { setBusy(false); }
  }

  async function openListing(id: number) {
    setError('');
    try { const item = await api<Listing>(`listings/${id}`); setDetail(item); setReviewCategory(item.effective); } catch (err) { fail(err); }
  }

  async function update(values: Record<string, string | boolean>) {
    if (!detail) return;
    setBusy(true); setError('');
    try {
      setDetail(await api<Listing>(`listings/${detail.id}`, 'PATCH', values));
      setRevision(value => value + 1);
    } catch (err) { fail(err); } finally { setBusy(false); }
  }

  const all = Object.values(dashboard?.counts || {}).reduce((a, b) => a + b, 0);
  const owners = Object.entries(dashboard?.counts || {}).filter(([category]) => category.startsWith('PROPRIETARIO')).reduce((sum, [, n]) => sum + n, 0);
  const intermediaries = ['CORRETOR', 'IMOBILIARIA', 'INTERMEDIARIO'].reduce((sum, key) => sum + (dashboard?.counts[key] || 0), 0);
  const metrics = [
    { label: 'Anúncios captados', value: all, icon: Building2, color: 'blue', action: () => go('Anúncios') },
    { label: 'Potenciais proprietários', value: owners, icon: Users, color: 'teal', action: () => go('Proprietários') },
    { label: 'Intermediários identificados', value: intermediaries, icon: ShieldCheck, color: 'violet', action: () => go('Anúncios', { category: 'intermediaries' }) },
    { label: 'Novos anúncios · 24h', value: dashboard?.today || 0, icon: Gem, color: 'green', action: () => go('Anúncios', { days: '1' }) },
  ];

  if (!signed) return <main className="access">
    <form className="panel signin" onSubmit={authenticate}>
      <Brand />
      <h1>{ready ? 'Configurar administrador' : 'Acesso privado'}</h1>
      <p>{ready ? 'Crie uma senha com pelo menos 12 caracteres para o primeiro acesso.' : 'Entre para acessar sua base imobiliária local.'}</p>
      {error && <div className="error" role="alert">{error}</div>}
      <label>Senha<input name="password" required minLength={12} maxLength={200} type="password" autoComplete={ready ? 'new-password' : 'current-password'} /></label>
      <button className="primary" disabled={busy || ready === undefined}>{ready ? 'Criar senha e entrar' : 'Entrar'}</button>
    </form>
  </main>;

  return <div className="shell">
    <div className="titlebar"><button className="plain nav-toggle" aria-label="Alternar menu" onClick={() => setNav(!nav)}><Menu size={19}/></button><House size={16}/><span>CS CAPTA INTELLIGENCE PRO</span><span className="title-right"><i/> Ambiente local</span></div>
    <aside className={nav ? 'sidebar expanded' : 'sidebar'}>
      <Brand />
      <nav aria-label="Menu principal">{menu.map(([label, Icon]) =>
        <button key={label} className={page === label ? 'active' : ''} onClick={() => go(label)}><Icon size={21}/>{label}</button>
      )}</nav>
      <div className="local"><Database size={22}/><div>Modo local<small><i/> Banco de dados conectado</small></div></div>
    </aside>
    <main className={home ? 'workspace home' : 'workspace'}>
      <div className="main-column">
        {home ? <header className="hero">
          <div className="product">CS CAPTA INTELLIGENCE <em>PRO</em></div>
          <p>Central privada de inteligência imobiliária</p>
          <div className="welcome"><h1>Bem-vindo ao painel</h1><p>Consulte suas captações, revise os sinais de propriedade e acompanhe as oportunidades da sua região.</p></div>
        </header> : <header className="page-header"><h1>{page}</h1></header>}
        {!detail && error && <div className="error" role="alert">{error}</div>}
        {notice && <div className="notice" role="status">{notice}</div>}
        {showTable && <form className="search" onSubmit={event => { event.preventDefault(); filter('q', search.trim()); }}>
          <Search size={21}/><input aria-label="Buscar imóveis" placeholder="Buscar por cidade ou bairro (ex.: Praia Grande, Canto do Forte)" value={search} onChange={event => setSearch(event.target.value)}/><button className="primary">Buscar</button>
        </form>}
        {home && <section className="metrics" aria-label="Indicadores">{metrics.map(({ label, value, icon: Icon, color, action }) =>
          <button className={`metric ${color}`} key={label} onClick={action}><Icon size={29}/><span>{label}<strong>{number(value)}</strong></span></button>
        )}</section>}
        {showTable && <>
          <div className="filters">
            {[
              ['state', 'UF', Object.keys(municipalities).length ? Object.keys(municipalities).sort() : dashboard?.options.state || []],
              ['city', 'Cidade', municipalities[filters.state] || dashboard?.options.city || []],
              ['neighborhood', 'Bairro', dashboard?.options.neighborhood || []],
              ['purpose', 'Finalidade', dashboard?.options.purpose || []],
              ['kind', 'Tipo', dashboard?.options.kind || []],
            ].map(([key, label, modes]) => <label key={String(key)}>{label}<select value={filters[String(key)] || ''} onChange={event => filter(String(key), event.target.value)}>
              <option value="">Todos</option>{(modes as string[]).map(name => <option key={name}>{name}</option>)}
            </select></label>)}
            <label>Período<select value={filters.days ?? defaults[page]?.days ?? ''} onChange={event => filter('days', event.target.value)}>
              <option value="">Todo o período</option><option value="1">Últimas 24 horas</option><option value="7">Últimos 7 dias</option><option value="30">Últimos 30 dias</option>
            </select></label>
          </div>
          {!home && <div className="filters extended">
            <label>Classificação<select value={filters.category ?? defaults[page]?.category ?? ''} onChange={event => filter('category', event.target.value)}>
              <option value="">Todas</option><option value="owners">Proprietários</option><option value="intermediaries">Intermediários</option>
              {Object.entries(categories).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
            </select></label>
            <label>Preço mínimo (R$)<input type="number" min="0" value={filters.minimum ? Number(filters.minimum) / 100 : ''} onChange={event => filter('minimum', String(Math.round(Number(event.target.value) * 100)))}/></label>
            <label>Preço máximo (R$)<input type="number" min="0" value={filters.maximum ? Number(filters.maximum) / 100 : ''} onChange={event => filter('maximum', String(Math.round(Number(event.target.value) * 100)))}/></label>
            <label className="checkbox"><input type="checkbox" checked={filters.reduction === 'true'} onChange={event => filter('reduction', String(event.target.checked))}/>Redução de preço</label>
          </div>}
          {page === 'Duplicados' && <p className="muted">A lista reúne anúncios de URLs distintas com mesmo título, tipo, finalidade, localidade e preço. Confira as fichas antes de concluir que se trata do mesmo imóvel.</p>}
          {page === 'Relatórios' && <section className="panel exports"><h2><FileDown size={20}/>Exportar seleção</h2><p>Os arquivos incluem os imóveis que correspondem aos filtros atuais.</p><div>{['csv', 'xlsx', 'pdf', 'json'].map(format => <a key={format} className="secondary" href={`/api/export/${format}?${params}`}>{format.toUpperCase()}</a>)}</div></section>}
          <section className="panel results">
            <div className="section-title"><h2><Gem size={23}/>{home ? 'Anúncios recentes' : 'Resultados'}</h2>
              {home ? <button className="link" onClick={() => go('Anúncios', filters)}>Ver todos os anúncios <ArrowRight size={15}/></button> : <span className="muted">{number(total)} imóveis</span>}
            </div>
            {loading ? <div className="empty" role="status">Carregando anúncios…</div> : items.length ? <>
              <div className="listing-table">
                <div className="listing headings"><span>Imóvel</span><span>Localidade</span><span>Preço</span><span>Pontuação</span><span>Classificação</span></div>
                {items.map(item => <button key={item.id} className="listing" onClick={() => openListing(item.id)}>
                  <span><b>{item.title}</b><small>{item.kind} · {item.purpose}</small></span>
                  <span>{item.city}/{item.state}<small>{item.neighborhood}</small></span><span>{money(item.price)}</span>
                  <span className="points"><progress max={100} value={item.score}/>{item.score}/100</span>
                  <span className="badge">{categories[item.effective]}</span>
                </button>)}
              </div>
              {total > 20 && <div className="paging"><button className="secondary" disabled={!offset} onClick={() => setOffset(offset - 20)}>Anterior</button><span>{offset + 1}–{Math.min(offset + 20, total)} de {total}</span><button className="secondary" disabled={offset + 20 >= total} onClick={() => setOffset(offset + 20)}>Próxima</button></div>}
            </> : <div className="empty"><Building2 size={34}/><strong>{all ? 'Nenhum anúncio corresponde aos filtros.' : 'Sua base imobiliária está vazia'}</strong>
              <span>{all ? 'Ajuste a busca ou limpe os filtros.' : 'Importe um arquivo autorizado para começar a analisar imóveis.'}</span>
              <button className="secondary" onClick={() => all ? go(page) : go('Captação')}>{all ? 'Limpar filtros' : 'Importar anúncios'}</button>
            </div>}
          </section>
        </>}
        {page === 'Treinamento' && <Training fail={fail} />}
        {page === 'Agendamentos' && <Schedules fail={fail} />}
        {page === 'Mapa' && <section className="panel form"><h2><MapPin size={20}/>Anúncios por estado</h2>
          <StateMap cities={dashboard?.cities || []} selected={filters.state} onSelect={state => filter('state', state)}/>
          <p>Malhas e referência de municípios do IBGE.</p>
        </section>}
        {page === 'Captação' && <>
          <form className="panel form" onSubmit={ingest}>
            <h2><UploadCloud size={22}/>Importar arquivo autorizado</h2>
            <p>Use um CSV UTF-8 ou uma página HTML autorizada com anúncios RealEstateListing em JSON-LD. O limite é de 2 MB. Para atualizar os dados, use as mesmas URLs.</p>
            <details><summary>Ver colunas obrigatórias</summary><code>url;titulo;uf;cidade;bairro;tipo;finalidade;preco;descricao</code><p>Use a sigla da UF e informe o preço em reais, sem símbolo de moeda.</p></details>
            <label>Fonte<input name="source" required maxLength={250} placeholder="Nome da fonte ou do responsável pelo arquivo"/></label>
            <label>Referência da autorização<input name="permission" required maxLength={2000} placeholder="Referência para coleta, armazenamento e uso comercial"/></label>
            <label>Arquivo CSV ou HTML<input type="file" name="file" accept=".csv,.html,.htm,text/csv,text/html" required/></label>
            <label>Finalidade dos anúncios em HTML<select name="purpose"><option>Venda</option><option>Locação</option></select></label>
            <button className="primary" disabled={busy}><Plus size={17}/>{busy ? 'Importando…' : 'Importar arquivo'}</button>
          </form>
          <section className="panel form"><h2><Activity size={20}/>Histórico de importações</h2>
            {runs.length ? runs.map(run => <article className="history" key={run.id}><strong>{run.source}</strong><span>{date(run.created)} · {run.inserted} novos · {run.updated} atualizados</span><small>{run.permission}</small></article>) : <p>Nenhuma importação registrada.</p>}
          </section>
        </>}
        {page === 'Configurações' && <section className="panel form">
          <h2><ShieldCheck size={21}/>Sessão administrativa</h2>
          <p>Endereço local {location.origin}. O banco de dados fica na pasta <code>data</code>.</p>
          <p>Última importação {dashboard?.latest ? date(dashboard.latest) : 'ainda pendente'}.</p>
          <button className="secondary" onClick={async () => { try { await api('logout', 'POST'); setDetail(undefined); setSigned(false); go('Início'); } catch (err) { fail(err); } }}><LogOut size={17}/>Encerrar sessão</button>
        </section>}
      </div>
      {home && <aside className="insights">
        <section className="panel region"><h2><MapPin size={19}/>Cobertura da base</h2>
          <div className="region-body"><div><span>{number(dashboard?.cities.length || 0)}</span><p>{dashboard?.cities.length === 1 ? 'município com anúncios' : 'municípios com anúncios'}</p>
            <button className="link" onClick={() => go('Mapa')}>Abrir mapa <ArrowRight size={14}/></button></div>
            <StateMap cities={dashboard?.cities || []} onSelect={state => go('Anúncios', { state })}/>
          </div>
          {dashboard?.cities[0] && <button className="link" onClick={() => go('Anúncios', { city: dashboard.cities[0].city, state: dashboard.cities[0].state })}>{dashboard.cities[0].city}/{dashboard.cities[0].state}<ArrowRight size={14}/></button>}
        </section>
        <section className="panel chart"><h2><ChartNoAxesColumn size={19}/>Distribuição por cidade</h2>
          <div className="distribution"><Donut cities={dashboard?.cities || []} total={all}/>
            <div className="legend">{dashboard?.cities.length ? dashboard.cities.slice(0, 5).map((entry, index) =>
              <button key={entry.state + entry.city} onClick={() => go('Anúncios', { city: entry.city, state: entry.state })}><i style={{ background: colors[index] }}/>{entry.city} <b>{entry.total}</b></button>
            ) : <small>Carregue anúncios para ver a distribuição.</small>}</div>
          </div>
        </section>
        <section className="panel chart"><h2><Activity size={19}/>Captações da semana</h2><Timeline days={dashboard?.days || []}/></section>
        <section className="panel system"><h2><ShieldCheck size={19}/>Inteligência do sistema</h2>
          <button onClick={() => go('Duplicados')}><Copy size={19}/> Possíveis duplicados <b>{dashboard?.duplicates || 0}</b></button>
          <button onClick={() => go('Anúncios', { reduction: 'true' })}><ArrowDown size={19}/> Reduções de preço <b>{dashboard?.reductions || 0}</b></button>
          <button onClick={() => go('Anúncios', { category: 'AGUARDANDO_REVISAO' })}><CircleHelp size={19}/> Aguardando revisão <b>{dashboard?.counts.AGUARDANDO_REVISAO || 0}</b></button>
          <button onClick={() => go('Anúncios', { days: '1' })}><Plus size={19}/> Novos anúncios <b>{dashboard?.today || 0}</b></button>
        </section>
      </aside>}
    </main>
    {detail && <div className="backdrop" onClick={event => { if (event.target === event.currentTarget) setDetail(undefined); }}>
      <section className="panel modal form" role="dialog" aria-modal="true" aria-labelledby="detail-heading" onKeyDown={event => { if (event.key === 'Escape') setDetail(undefined); }}>
        <button autoFocus className="close plain" aria-label="Fechar ficha" onClick={() => setDetail(undefined)}><X size={23}/></button>
        <h2 id="detail-heading">{detail.title}</h2><p>{detail.city}/{detail.state} · {detail.neighborhood} · {detail.kind}</p>
        {error && <div className="error" role="alert">{error}</div>}
        <strong className="price">{money(detail.price)}</strong>
        <p>{detail.description || 'Sem descrição na fonte.'}</p>
        <p>{categories[detail.effective]} · {detail.score}/100 pelas regras v1.0</p>
        <p>Indícios no anúncio {JSON.parse(detail.evidence).join(', ') || 'ausentes'}.</p>
        <a className="link" href={detail.url} target="_blank" rel="noreferrer">Abrir anúncio em {detail.source}<ArrowRight size={16}/></a>
        <button className="secondary" disabled={busy} onClick={() => update({ favorite: !detail.favorite })}><Star size={16}/>{detail.favorite ? 'Retirar dos favoritos' : 'Adicionar aos favoritos'}</button>
        <label>Etapa comercial<select value={detail.stage} disabled={busy} onChange={event => update({ stage: event.target.value })}>
          <option value="">Fora da carteira</option>{['Novo', 'Em análise', 'Em negociação', 'Concluído', 'Descartado'].map(stage => <option key={stage}>{stage}</option>)}
        </select></label>
        <h3>Revisão manual</h3>
        <form key={detail.id} className="review" onSubmit={event => {
          event.preventDefault(); const form = new FormData(event.currentTarget);
          update({ category: reviewCategory, evidence: String(form.get('evidence')),
            identity_evidence: String(form.get('identity') || ''), title_evidence: String(form.get('titleEvidence') || '') });
        }}>
          <label>Classificação<select name="category" value={reviewCategory} onChange={event => setReviewCategory(event.target.value)}>{Object.entries(categories).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
          <label>Justificativa<textarea name="evidence" required maxLength={2000}/></label>
          {reviewCategory === 'PROPRIETARIO_VERIFICADO' && <>
            <label>Referência da verificação de identidade<input name="identity" required maxLength={2000}/></label>
            <label>Referência da comprovação de titularidade<input name="titleEvidence" required maxLength={2000}/></label>
          </>}
          <button className="primary" disabled={busy}>Registrar revisão</button>
        </form>
        {!!detail.reviews?.length && <div><h3>Revisões anteriores</h3>{detail.reviews.map(row => <p key={row.id}>{categories[row.category]} · {row.evidence}{row.identity_evidence && <><br/>Identidade · {row.identity_evidence}<br/>Titularidade · {row.title_evidence}</>}</p>)}</div>}
        {!!detail.prices?.length && <div><h3>Histórico de preço</h3>{detail.prices.map(row => <p key={row.id}>{date(row.created)} · {money(row.previous)} → {money(row.current)}</p>)}</div>}
      </section>
    </div>}
  </div>;
}

function Brand() {
  return <div className="brand"><House size={37} strokeWidth={2.4}/><strong>CS CAPTA<br/>INTELLIGENCE <em>PRO</em></strong><small>Central privada de<br/>inteligência imobiliária</small></div>;
}

type TrainingReport = { model: string; train: number; validation: number; test: number; validation_f1: number; precision: number; recall: number; f1: number; matrix: number[][]; false_positives: number; false_negatives: number; created: string };
function Training({ fail }: { fail: (error: unknown) => void }) {
  const [report, setReport] = useState<TrainingReport | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api<TrainingReport | null>('training').then(setReport).catch(fail); }, []);
  async function run() {
    setBusy(true);
    try {
      await api('training', 'POST', {});
      setReport(await api<TrainingReport>('training'));
    } catch (error) { fail(error); } finally { setBusy(false); }
  }
  const metric = (value: number) => value.toLocaleString('pt-BR', { style: 'percent', maximumFractionDigits: 1 });
  return <section className="panel form">
    <h2><ShieldCheck size={20}/>Treinamento supervisionado local</h2>
    <p>O experimento usa as revisões manuais de proprietários verificados e intermediários. São necessárias pelo menos 10 descrições distintas por classe. A classificação operacional continua usando regras e revisões.</p>
    <button className="primary" disabled={busy} onClick={run}>{busy ? 'Treinando e avaliando…' : 'Treinar e avaliar modelo'}</button>
    {report && <div className="history">
      <h3>{report.model}</h3>
      <p>{date(report.created)} · {report.train} treino · {report.validation} validação · {report.test} teste</p>
      <p>F1 na validação {metric(report.validation_f1)}.</p>
      <p>No teste reservado, precisão {metric(report.precision)}, recall {metric(report.recall)} e F1 {metric(report.f1)}.</p>
      <p>Falsos positivos {report.false_positives} · Falsos negativos {report.false_negatives}.</p>
      <table className="confusion"><caption>Matriz de confusão no teste</caption><thead><tr><th>Classe real</th><th>Intermediário previsto</th><th>Proprietário previsto</th></tr></thead>
        <tbody><tr><th>Intermediário</th><td>{report.matrix[0][0]}</td><td>{report.matrix[0][1]}</td></tr>
        <tr><th>Proprietário</th><td>{report.matrix[1][0]}</td><td>{report.matrix[1][1]}</td></tr></tbody>
      </table>
    </div>}
  </section>;
}

type Job = { id: number; filename: string; source: string; status: string; due: number; last_result: string };
type Jobs = { jobs: Job[]; events: { id: number; job: number; message: string; created: string }[] };
function Schedules({ fail }: { fail: (error: unknown) => void }) {
  const [data, setData] = useState<Jobs>({ jobs: [], events: [] });
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    const poll = async () => {
      try {
        const result = await api<Jobs>('schedules');
        if (active) setData(result);
      } catch (error) { if (active) fail(error); }
    };
    void poll();
    const timer = setInterval(poll, 5000);
    return () => { active = false; clearInterval(timer); };
  }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    setBusy(true);
    try {
      await api('schedules', 'POST', { ...Object.fromEntries(values), interval: Number(values.get('interval')) });
      setData(await api<Jobs>('schedules')); form.reset();
    } catch (error) { fail(error); } finally { setBusy(false); }
  }
  async function change(job: Job, status: string) {
    if (status === 'cancelled' && !confirm('Cancelar definitivamente este agendamento?')) return;
    setBusy(true);
    try {
      await api('schedules/' + job.id, 'PATCH', { status });
      setData(await api<Jobs>('schedules'));
    } catch (error) { fail(error); } finally { setBusy(false); }
  }
  return <>
    <form className="panel form" onSubmit={submit}>
      <h2><Activity size={20}/>Monitorar arquivo autorizado</h2>
      <p>Coloque o CSV UTF-8 em <code>data/inbox</code>. O aplicativo processa uma nova versão quando o conteúdo do arquivo muda e precisa estar aberto no horário da execução.</p>
      <label>Nome do arquivo<input name="filename" required placeholder="imoveis.csv"/></label>
      <label>Fonte<input name="source" required maxLength={250}/></label>
      <label>Referência da autorização<input name="permission" required maxLength={2000}/></label>
      <label>Intervalo em minutos<input name="interval" type="number" min="5" max="10080" defaultValue="15" required/></label>
      <button className="primary" disabled={busy}>Agendar importação</button>
    </form>
    <section className="panel form"><h2>Agendamentos</h2>
      {!data.jobs.length && <p>Nenhum agendamento disponível.</p>}
      {data.jobs.map(job => <article key={job.id} className="history">
        <strong>{job.source} · {job.filename}</strong>
        <span>{job.status === 'active' ? 'Próxima execução ' + new Date(job.due * 1000).toLocaleString('pt-BR') : job.status === 'paused' ? 'Pausado' : 'Cancelado'}</span>
        {job.last_result && <small>{job.last_result}</small>}
        {job.status !== 'cancelled' && <div className="actions">
          <button className="secondary" disabled={busy} onClick={() => change(job, job.status === 'active' ? 'paused' : 'active')}>{job.status === 'active' ? 'Pausar' : 'Retomar'}</button>
          <button className="secondary" disabled={busy} onClick={() => change(job, 'cancelled')}>Cancelar</button>
        </div>}
      </article>)}
    </section>
    <section className="panel form"><h2>Eventos recentes</h2>
      {!data.events.length && <p>Nenhum evento registrado.</p>}
      {data.events.map(event => <p key={event.id}>#{event.job} · {date(event.created)} · {event.message}</p>)}
    </section>
  </>;
}

function StateMap({ cities, selected, onSelect }: { cities: Dashboard['cities']; selected?: string; onSelect: (state: string) => void }) {
  const counts = new Map<string, number>();
  cities.forEach(({ state, total }) => counts.set(state, (counts.get(state) || 0) + total));
  return <svg className="brazil" viewBox="-5 0 414 409" aria-label="Mapa de anúncios por unidade federativa">
    {Object.entries(states).map(([state, geometry]) => {
      const total = counts.get(state) || 0;
      const title = `${state} · ${number(total)} anúncios`;
      return <path key={state} d={geometry} tabIndex={0} role="button" aria-label={title}
        fill={selected === state ? '#39e8f5' : total ? '#188c98' : '#17364c'}
        onClick={() => onSelect(state)} onKeyDown={event => { if (['Enter', ' '].includes(event.key)) { event.preventDefault(); onSelect(state); } }}>
        <title>{title}</title>
      </path>;
    })}
  </svg>;
}

function Donut({ cities, total }: { cities: Dashboard['cities']; total: number }) {
  let start = 0;
  const slices = cities.slice(0, 5).map(({ total: value }, index) => {
    const stop = start + 100 * value / total;
    const slice = `${colors[index]} ${start}% ${stop}%`; start = stop;
    return slice;
  });
  const background = slices.length ? `conic-gradient(${slices.join(',')}, #31435b ${start}% 100%)` : undefined;
  return <div className="donut" aria-label={`${total} anúncios`} style={{ background }}><div><strong>{number(total)}</strong><small>anúncios</small></div></div>;
}

function Timeline({ days }: { days: Dashboard['days'] }) {
  const entries = new Map(days.map(row => [row.day, row.total]));
  const peak = Math.max(1, ...days.map(row => row.total));
  const week = Array.from({ length: 7 }, (_, index) => {
    const day = new Date(); day.setUTCDate(day.getUTCDate() + index - 6);
    return { label: day.toLocaleDateString('pt-BR', { weekday: 'short', timeZone: 'UTC' }).replace('.', ''), total: entries.get(day.toISOString().slice(0, 10)) || 0 };
  });
  return <div className="timeline" aria-label="Anúncios por dia">{week.map((day, index) => <div key={index} title={`${day.label} · ${day.total} anúncios`}>
    <span className="bar" style={{ height: `${Math.max(2, day.total / peak * 82)}px` }}/><small>{day.label}</small>
  </div>)}</div>;
}

createRoot(document.getElementById('root')!).render(<App />);
