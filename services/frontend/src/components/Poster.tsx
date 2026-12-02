import { useState } from "react";

// Same title → same colour, so a movie keeps its look between pages.
export function posterColour(title: string): string {
  let hash = 0;
  for (const ch of title) {
    hash = (hash * 31 + ch.charCodeAt(0)) % 360;
  }
  return `hsl(${hash} 45% 32%)`;
}

// The poster image, or a coloured box with the title when the image is
// missing (the seed's /posters/... files don't exist yet). Only same-site
// paths are used: no external image URLs.
export function Poster({ url, title }: { url: string; title: string }) {
  const [failed, setFailed] = useState(false);
  const sameSite = url.startsWith("/") && !url.startsWith("//");

  if (failed || !sameSite) {
    return (
      <div className="poster poster-fallback" style={{ background: posterColour(title) }}>
        <span>{title}</span>
      </div>
    );
  }
  return <img className="poster" src={url} alt={`Poster of ${title}`} onError={() => setFailed(true)} />;
}
