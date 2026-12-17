import { formatEta } from '../rideStatus';

interface Props {
  driverName: string;
  carPlate: string;
  distanceKm: number | null;
  etaMin: number | null;
}

export function EtaCard({ driverName, carPlate, distanceKm, etaMin }: Props) {
  return (
    <section aria-label="Інформація про водія" className="eta-card">
      <h2>{driverName}</h2>
      <p className="eta-card__plate">{carPlate}</p>
      {etaMin === null || distanceKm === null ? (
        <p>Очікуємо координати водія…</p>
      ) : (
        <>
          <p className="eta-card__eta">{formatEta(etaMin)}</p>
          <p className="eta-card__distance">{distanceKm.toFixed(1)} км до точки подачі</p>
        </>
      )}
    </section>
  );
}
