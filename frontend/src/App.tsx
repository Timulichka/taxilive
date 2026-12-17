import { useState } from 'react';
import { EtaCard } from './components/EtaCard';
import { RideStatusBadge } from './components/RideStatusBadge';
import type { RideStatus } from './rideStatus';

const FLOW: RideStatus[] = ['created', 'assigned', 'driver_arrived', 'in_progress', 'completed'];

export default function App() {
  const [step, setStep] = useState(1);
  const status = FLOW[step];
  return (
    <main>
      <h1>TaxiLive</h1>
      <RideStatusBadge status={status} />
      <EtaCard driverName="Олександр" carPlate="AA 1234 KT" distanceKm={1.1} etaMin={4} />
      <button type="button" onClick={() => setStep((s) => Math.min(s + 1, FLOW.length - 1))}>
        Наступний статус (демо)
      </button>
    </main>
  );
}
