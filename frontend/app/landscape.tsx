// Deterministic ridgelines keep the print identical on the server and client.
const layers = [
  [
    456, 465, 410, 447, 410, 390, 430, 377, 395, 346, 320, 349, 310, 275, 320,
    295, 338,
  ],
  [
    485, 470, 435, 480, 447, 489, 448, 456, 395, 454, 391, 371, 403, 358, 403,
    354, 332,
  ],
  [
    382, 418, 399, 447, 463, 511, 530, 515, 496, 510, 477, 439, 451, 417, 455,
    410, 384,
  ],
  [
    444, 480, 486, 503, 541, 551, 566, 594, 536, 524, 509, 487, 509, 484, 478,
    457, 448,
  ],
  [
    546, 524, 557, 562, 610, 603, 629, 627, 595, 610, 568, 532, 542, 503, 508,
    470, 462,
  ],
  [
    598, 587, 596, 615, 647, 673, 688, 704, 676, 647, 630, 599, 594, 581, 543,
    540, 499,
  ],
  [
    604, 651, 652, 690, 693, 715, 736, 750, 756, 714, 709, 671, 661, 635, 593,
    580, 543,
  ],
];
function noise(x: number) {
  return Math.sin(x * 409) * 0.5 + Math.cos(x * 71) * 0.5;
}
function ridge(a: number[], x: number) {
  const i = Math.min(15, Math.floor(x / 60));
  return (
    a[i] +
    (a[i + 1] - a[i]) * (x / 60 - i) +
    4 * Math.sin(x / 11) +
    3 * noise(x)
  );
}
export default function Landscape() {
  return (
    <svg
      className="landscape"
      viewBox="0 0 960 800"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden
    >
      <defs>
        <linearGradient id="sky" x2="0" y2="1">
          <stop stopColor="#f9cf9f" />
          <stop offset=".46" stopColor="#ffe6bc" />
          <stop offset="1" stopColor="#f49561" />
        </linearGradient>
        <linearGradient id="sun" x2="0" y2="1">
          <stop stopColor="#ed5b32" />
          <stop offset="1" stopColor="#ffae62" />
        </linearGradient>
        <filter id="paper">
          <feTurbulence
            baseFrequency=".66"
            numOctaves="3"
            stitchTiles="stitch"
          />
        </filter>
      </defs>
      <path fill="url(#sky)" d="M0 0h960v800H0z" />
      <g stroke="#b56742" strokeWidth=".8" opacity=".35" fill="none">
        {Array.from({ length: 9 }, (_, i) => (
          <circle key={i} cx="580" cy="308" r={139 + i * i * 4} />
        ))}
      </g>
      <circle cx="580" cy="308" r="114" fill="url(#sun)" />
      <path
        stroke="#fff3d9"
        opacity=".7"
        d="M265 288h220m-275 4h248m162 36h239m-194 4h83M128 354h298"
      />
      {layers.map((layer, i) => {
        const line = Array.from(
          { length: 481 },
          (_, j) => j * 2 + "," + ridge(layer, j * 2).toFixed(0),
        ).join(" ");
        return (
          <g
            key={i}
            fill={
              [
                "#eea074",
                "#dc805b",
                "#b76249",
                "#854d40",
                "#4e4740",
                "#263d39",
                "#162f2d",
              ][i]
            }
          >
            <polygon points={line + " 960,800 0,800"} />
            {i >= 3 && (
              <path
                d={Array.from({ length: 238 }, (_, k) => {
                  const x = k * 4 + 2,
                    y = Math.round(ridge(layer, x)) + 4,
                    h = Math.round(
                      (1.2 + noise(x + i)) * (i - 2) * (i === 6 ? 8 : 4),
                    ),
                    w = Math.round(h / 5);
                  return `M${x - w} ${y}l${w} -${h} ${w} ${h}z`;
                }).join("")}
              />
            )}
          </g>
        );
      })}
      <path
        fill="none"
        stroke="#643f32"
        strokeWidth="2"
        d="M300 220q11 -1 16 5q4 -10 14 -12m-6 25q8 -2 13 3q2 -7 12 -10m-95 -27q9 -2 15 3q1 -6 11 -9"
      />
      <rect
        width="960"
        height="800"
        filter="url(#paper)"
        opacity=".16"
        style={{ mixBlendMode: "multiply" }}
      />
    </svg>
  );
}
