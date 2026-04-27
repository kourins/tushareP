



import type { PluginRuntimeChannel } from "./types-channel.js";

type RuntimeTelegramOps = Pick<
  PluginRuntimeChannel["telegram"],
  | "auditGroupMembership"
  | "probeTelegram"
  | "sendMessageTelegram"
  | "sendPollTelegram"
  | "monitorTelegramProvider"
> & {
  typing: Pick<PluginRuntimeChannel["telegram"]["typing"], "pulse">;
  conversationActions: Pick<
    PluginRuntimeChannel["telegram"]["conversationActions"],
    | "editMessage"
    | "editReplyMarkup"
    | "deleteMessage"
    | "renameTopic"
    | "pinMessage"
    | "unpinMessage"
  >;
};

export const runtimeTelegramOps = {
  auditGroupMembership: auditTelegramGroupMembershipImpl,
  probeTelegram: probeTelegramImpl,
  sendMessageTelegram: sendMessageTelegramImpl,
  sendPollTelegram: sendPollTelegramImpl,
  monitorTelegramProvider: monitorTelegramProviderImpl,
  typing: {
    pulse: sendTypingTelegramImpl,
  },
  conversationActions: {
    editMessage: editMessageTelegramImpl,
    editReplyMarkup: editMessageReplyMarkupTelegramImpl,
    deleteMessage: deleteMessageTelegramImpl,
    renameTopic: renameForumTopicTelegramImpl,
    pinMessage: pinMessageTelegramImpl,
    unpinMessage: unpinMessageTelegramImpl,
  },
} satisfies RuntimeTelegramOps;
