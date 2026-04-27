export interface KeyedTaskHooks {
  onEnqueue?: () => void;
  onSettle?: () => void;
}

export interface KeyedTaskOptions<T> {
  tails: Map<string, Promise<void>>;
  key: string;
  task: () => Promise<T>;
  hooks?: KeyedTaskHooks;
}

export async function enqueueKeyedTask<T>(options: KeyedTaskOptions<T>): Promise<T> {
  const { tails, key, task, hooks } = options;
  const previous = tails.get(key) ?? Promise.resolve();
  
  hooks?.onEnqueue?.();
  
  const current = (async () => {
    try {
      await previous;
    } catch {
      // ignore previous task failure to keep queue moving
    }
    return await task();
  })();
  
  let settled: Promise<void>;
  settled = (async () => {
    try {
      await current;
    } catch {
      // ignore
    } finally {
      hooks?.onSettle?.();
      if (tails.get(key) === settled) {
        tails.delete(key);
      }
    }
  })();
  
  tails.set(key, settled);
  return await current;
}

export class KeyedAsyncQueue {
  private readonly tails = new Map<string, Promise<void>>();

  getTailMapForTesting(): Map<string, Promise<void>> {
    return this.tails;
  }

  async enqueue<T>(key: string, task: () => Promise<T>, hooks?: KeyedTaskHooks): Promise<T> {
    return await enqueueKeyedTask({
      tails: this.tails,
      key,
      task,
      hooks,
    });
  }
}
