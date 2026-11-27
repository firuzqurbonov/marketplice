import { ArrowRight, Bike, CheckCircle2, Store } from 'lucide-react';
import { api } from '../lib/api';
import { navigate } from '../lib/helpers';
import { useStore, useTask } from '../context';
import { Button } from './ui';

export default function CourierJoinCard({ wide = false }) {
  const { data, identity, refresh } = useStore();
  const { run, busy } = useTask();
  if (!identity || identity.isAdmin) return null;
  const ownsShop = data.shops.some(shop => shop.owner === identity.username);
  const courier = identity.role === 'courier';
  return <section className={`courier-join-card ${wide ? 'join-wide' : ''}`}>
    <span className="join-icon">{ownsShop ? <Store size={25} /> : courier ? <CheckCircle2 size={25} /> : <Bike size={27} />}</span>
    <div><span className="eyebrow">{courier ? 'ВАШ КАБИНЕТ КУРЬЕРА' : 'ДОСТАВЛЯЙТЕ ВМЕСТЕ С SAVDO'}</span>
      <h3>{courier ? 'Вы уже в команде' : ownsShop ? 'У вас уже есть магазин' : 'Хотите стать курьером?'}</h3>
      <p>{courier ? 'Принимайте свободные заказы и управляйте своим статусом.' : ownsShop ? 'Владеть магазином и работать курьером одновременно нельзя.' : 'Если у вас нет магазина, можно начать принимать доставки со своего аккаунта.'}</p>
    </div>
    {courier ? <Button variant="secondary" onClick={() => navigate('/courier')}>Мои доставки<ArrowRight size={16} /></Button>
      : <Button busy={busy} disabled={ownsShop} icon={Bike} onClick={async () => {
        const result = await run(() => api('/couriers/join/', { method: 'POST' }), 'Теперь вы курьер! Можно принимать доставки.');
        if (result) navigate('/courier');
        else await refresh();
      }}>Стать курьером</Button>}
  </section>;
}
