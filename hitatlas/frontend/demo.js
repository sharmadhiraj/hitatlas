const DEMO_CITIES = [
  ["New York", "US", 40.71, -74.0, 5],
  ["San Francisco", "US", 37.77, -122.42, 4],
  ["Toronto", "CA", 43.65, -79.38, 2],
  ["Mexico City", "MX", 19.43, -99.13, 2],
  ["Sao Paulo", "BR", -23.55, -46.63, 3],
  ["Buenos Aires", "AR", -34.6, -58.38, 1],
  ["London", "GB", 51.51, -0.13, 5],
  ["Paris", "FR", 48.86, 2.35, 3],
  ["Berlin", "DE", 52.52, 13.4, 3],
  ["Amsterdam", "NL", 52.37, 4.9, 2],
  ["Madrid", "ES", 40.42, -3.7, 2],
  ["Stockholm", "SE", 59.33, 18.07, 1],
  ["Moscow", "RU", 55.76, 37.62, 2],
  ["Cairo", "EG", 30.04, 31.24, 1],
  ["Lagos", "NG", 6.52, 3.38, 2],
  ["Johannesburg", "ZA", -26.2, 28.05, 1],
  ["Dubai", "AE", 25.2, 55.27, 2],
  ["Mumbai", "IN", 19.08, 72.88, 4],
  ["Bangalore", "IN", 12.97, 77.59, 3],
  ["Kathmandu", "NP", 27.72, 85.32, 1],
  ["Singapore", "SG", 1.35, 103.82, 3],
  ["Jakarta", "ID", -6.21, 106.85, 2],
  ["Tokyo", "JP", 35.68, 139.65, 4],
  ["Seoul", "KR", 37.57, 126.98, 2],
  ["Sydney", "AU", -33.87, 151.21, 3],
  ["Auckland", "NZ", -36.85, 174.76, 1],
];

const DEMO_HISTORY_SIZE = 12;

function startDemo(onHit) {
  const total = DEMO_CITIES.reduce((sum, city) => sum + city[4], 0);
  const pickCity = () => {
    let roll = Math.random() * total;
    return DEMO_CITIES.find((city) => (roll -= city[4]) < 0) || DEMO_CITIES[0];
  };
  const visitorPool = Array.from({ length: 40 }, (_, i) => `demo${i}`);
  const jitter = (spread) => (Math.random() - 0.5) * spread;

  const makeHit = () => {
    const [city, country, lat, lng] = pickCity();
    return {
      id: visitorPool[Math.floor(Math.random() * visitorPool.length)],
      city,
      country,
      lat: lat + jitter(1),
      lng: lng + jitter(1),
    };
  };

  let age = 0;
  const past = Array.from({ length: DEMO_HISTORY_SIZE }, () => {
    age += 5000 + Math.random() * 40000;
    return { ...makeHit(), age };
  });
  for (const hit of past.reverse()) {
    onHit(hit, { replay: true, at: Date.now() - hit.age });
  }

  const next = () => {
    onHit(makeHit());
    setTimeout(next, 400 + Math.random() * 1800);
  };
  next();
}
