# is-a.dev: the register files (drafts, nothing sent)

Internal; not published (rule 14). Opening the pull request on `is-a-dev/register` needs the owner's go
(docs/DEPLOY.md, step 8).

## Set-up A (now): DNS only

One A record on the parent, every other name a CNAME to it: a new server IP is one file to change.

| File | Record | Serves |
|---|---|---|
| `rene.json` | A `<SERVER_IPV4>` | the parent: redirects to `app.` |
| `app.rene.json` | CNAME `rene.is-a.dev` | René (UI, `/api`, `/console`) |
| `auth.rene.json` | CNAME `rene.is-a.dev` | Authelia's sign-in portal until v2.0.0-beta.1; unused since ADR-122 (René's own sign-in is `app.`'s `/connexion`), may be dropped |
| `plane.rene.json` | CNAME `rene.is-a.dev` | Plane |
| `mail.rene.json` | CNAME `rene.is-a.dev` | Mailpit |
| `traefik.rene.json` | CNAME `rene.is-a.dev` | Traefik dashboard (admins only) |

Before sending: replace `<GITHUB_USERNAME>` (the owner's GitHub login: is-a.dev checks that the pull request's
author owns the parent before granting nested names) and `<SERVER_IPV4>` (the Hetzner server's public IPv4). The
files are is-a.dev's, public by nature: the IP is then in public DNS anyway, which is why the firewall opens only
80/443 and SSH stays on the tailnet. Add `"AAAA": ["<SERVER_IPV6>"]` to `rene.json` if the server keeps its IPv6
(Traefik listens on both).

Check before sending: is-a.dev's current rules (one pull request per name or several files in one; the parent
must exist first), and that no `proxied` field is set (an edge certificate for `*.is-a.dev` would not cover
`app.rene.is-a.dev`).

## Set-up B (later, if granted): our own Cloudflare zone

`rene.json` with NS records instead of A, pointing at the two name servers Cloudflare assigns when the zone
`rene.is-a.dev` is added (first check that Cloudflare's free plan accepts it as a zone). The nested files are
then dropped: the names live in our zone. Justification text for the pull request:

> **Why NS records for rene.is-a.dev**
>
> rene.is-a.dev hosts a self-hosted demo of a product-management assistant (a portfolio project): the app,
> its sign-in portal, an issue tracker and a mail catcher, each on its own name under rene.is-a.dev
> (app., auth., plane., mail., traefik.), with more to come (docs., a wiki). Delegating the subdomain lets us:
>
> - manage these names ourselves instead of sending one pull request per name to this repository;
> - put Cloudflare in front of the server (proxy, TLS at the edge, WAF), or a Cloudflare Tunnel so the server
>   opens no port at all and its IP leaves public DNS;
> - serve the project's documentation site, already on Cloudflare Workers, under the same name.
>
> The content is a professional portfolio demo, behind a sign-in; no mail is sent from the domain. We keep the
> zone's records within is-a.dev's terms of use.
