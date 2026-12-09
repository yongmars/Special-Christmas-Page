import { Link } from "@/lib/navigation";
import { mount, publicPath } from "@/lib/public-path";
import { asset, Context, Game, GameId, url } from "@/lib/types";
import { Heading } from "./Calendar";
import { Icon } from "./Icon";
import { Memory } from "./games/Memory";
import { Slide } from "./games/Slide";
import { Sorting } from "./games/sorting/Sorting";
import { Delivery } from "./games/delivery/Delivery";
import Trial from "./games/jigsaw/Trial";
const symbols = { memory: "card", slide: "grid", jigsaw: "puzzle", sorting: "gift", delivery: "gift" };
export function Games({ ctx, games }: { ctx: Context; games: Game[] }) {
  return (
    <section className="section" id="games">
      <Heading en="MINI GAMES" title="クリスマスの遊び場" icon="game" />
      <div className="game-cards">
        {games.map((g) => (
          <Link
            prefetch={false}
            className={"game-card " + g.id}
            href={url(ctx, g.href)}
            key={g.id}
          >
            <div className="game-art">
              <span className="stamp">
                <Icon name={symbols[g.id]} size={44} />
              </span>
              <small>12.{g.releaseDate.slice(-2)} {new Intl.DateTimeFormat("en", { weekday: "short", timeZone: "Asia/Tokyo" }).format(new Date(g.releaseDate)).toUpperCase()}</small>
            </div>
            <div className="game-info">
              <h3>{g.title}</h3>
              <span>
                <Icon
                  name={ctx.date < g.releaseDate ? "lock" : "game"}
                  size={15}
                />
                {ctx.date < g.releaseDate
                  ? "12月" + Number(g.releaseDate.slice(-2)) + "日公開"
                  : g.status === "ready"
                    ? "あそべます"
                    : "準備中"}
              </span>
            </div>
          </Link>
        ))}
        {mount && process.env.NEXT_PUBLIC_CHRISTMAS_JIGSAW_3D === "1" && (
          <a className="game-card jigsaw" href={publicPath("/games/jigsaw-3d/index.html")}>
            <div className="game-art">
              <span className="stamp"><Icon name="puzzle" size={44} /></span>
            </div>
            <div className="game-info">
              <h3>クリスマス3Dパズル</h3>
              <span><Icon name="game" size={15} />あそべます</span>
            </div>
          </a>
        )}
      </div>
    </section>
  );
}
export function GameDetail({
  ctx,
  g,
  onClear,
}: {
  ctx: Context;
  g: Game;
  onClear: (id: GameId) => void;
}) {
  const day = ctx.doors.find((d) => d.gameId === g.id)!.day;
  const image = (f: string) => asset(ctx, day, f);
  const active =
    ctx.date >= g.releaseDate && g.status === "ready";
  if (g.id === "sorting" && active) {
    return <Sorting ctx={ctx} game={g} onWin={() => onClear(g.id)} />;
  }
  if (g.id === "delivery" && active) {
    return <Delivery ctx={ctx} onWin={() => onClear("delivery")} />;
  }
  return (
    <article className="paper game-detail">
      <span className="eyebrow">
        MINI GAMES　 /　12.{g.releaseDate.slice(-2)}
      </span>
      <h1>{g.title}</h1>
      <p>{g.intro}</p>
      {active ? (
        <>
          {g.id === "memory" && (
            <Memory
              faces={g.faces!.map((f) => ({
                ...f,
                file: f.file ? image(f.file) : "",
              }))}
              backFile={g.backFile ? image(g.backFile) : undefined}
              onWin={() => onClear(g.id)}
            />
          )}
          {g.id === "slide" && (
            <Slide
              art={{ file: image(g.image!), alt: g.illustrationTitle ?? g.title }}
              hardArt={g.hardArt && { ...g.hardArt, file: image(g.hardArt.file) }}
              preview={ctx.preview}
              onWin={() => onClear(g.id)}
            />
          )}
          {g.id === "jigsaw" && (
            <Trial image={image(g.image!)} illustrationTitle={g.illustrationTitle ?? g.title} onWin={() => onClear(g.id)} />
          )}
        </>
      ) : (
        <div className="notice">
          <Icon name={ctx.date < g.releaseDate ? "lock" : "game"} />
          {ctx.date < g.releaseDate
            ? "12月" +
              Number(g.releaseDate.slice(-2)) +
              "日 0時（日本時間）に公開します。"
            : "準備中です。完成までお楽しみに。"}
        </div>
      )}
      <Link prefetch={false} className="backlink" href={url(ctx)}>
        お部屋にもどる
      </Link>
    </article>
  );
}
