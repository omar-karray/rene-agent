"use client";

import { ReneMark } from "@/components/kit/rene-mark";
import { fr } from "@/lib/i18n/fr";
import { ChatWindowReplica, TitleWords } from "./chat-replica";
import { LabSection, ReplayButton, Switcher, useTake } from "./controls";
import { LabHero } from "./lab-hero";
import { introOf, type SectionProps } from "./section-props";

/** The hero's size in an empty new chat (the brief: 40; today's `ReneHero` there is 48). */
export const NEW_CHAT_HERO_PX = 40;

/**
 * 2 · A new chat: the window's empty state (chat-thread.tsx: the hero, the intro sentence, « Pour commencer » and the
 * home page's starters) with the hero at 40 px playing the picked intro.
 */
export function NewChatSection({ picks, onPick, reduced }: SectionProps) {
  const take = useTake("intro");
  const t = fr;
  return (
    <LabSection
      id="new-chat"
      n={2}
      title="New chat"
      source="replica"
      note="The chat window's empty state with its real words and classes (chat-thread.tsx), drawn without the chat's provider, which calls the API. The header keeps today's four at rest (ReneMark). The hero plays the same intro as the sign-in, at 40 px."
      controls={
        <>
          <Switcher momentId="intro" value={picks.intro} onChange={(c) => onPick("intro", c)} />
          <ReplayButton take={take} />
        </>
      }
    >
      <ChatWindowReplica
        className="h-[560px]"
        title={
          <>
            <ReneMark size={16} />
            <TitleWords />
          </>
        }
      >
        <div className="flex flex-col gap-4 pt-1">
          <LabHero
            intro={introOf(picks)}
            name={t.chat.title}
            line={t.chat.heroLine}
            size={NEW_CHAT_HERO_PX}
            play={take.play}
            reduced={reduced}
            className="pt-3 pb-1"
          />
          <p className="text-sm leading-relaxed text-muted-foreground">{t.chat.intro}</p>
          <div className="flex flex-col gap-1.5">
            <p className="text-xs font-medium text-muted-foreground">{t.chat.starters.title}</p>
            {t.chat.starters.pages.accueil.map((s) => (
              <span key={s} lang="fr" className="rounded-lg border px-3 py-2 text-left text-sm">
                {s}
              </span>
            ))}
          </div>
        </div>
      </ChatWindowReplica>
    </LabSection>
  );
}
