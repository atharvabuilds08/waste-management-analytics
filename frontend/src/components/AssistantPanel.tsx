import React, { useState, useEffect, useRef } from 'react';
import { X, Send, Trash2, Bot, ArrowUpRight, Sparkles } from 'lucide-react';
import { apiRequest } from '../api';
import { ChatMessage, FilterState, ViewId } from '../types';

const QUICK_START_CHIPS = [
  'How many kilograms were recorded at the campus locations last month?',
  'Which location had the highest average daily waste?',
  'What does the segregation rate include?',
  'Why is the forecast unavailable for this selection?',
  'Show me records with unknown units or missing segregation status.',
  'How do I upload records from a spreadsheet?',
];

interface AssistantPanelProps {
  open: boolean;
  onClose: () => void;
  filters: FilterState;
  isDemo: boolean;
  onNavigate: (view: ViewId) => void;
}

export const AssistantPanel: React.FC<AssistantPanelProps> = ({
  open,
  onClose,
  filters,
  isDemo,
  onNavigate,
}) => {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [aiEnabled, setAiEnabled] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    apiRequest<{ messages: ChatMessage[]; ai_enabled: boolean }>(
      `/api/assistant/history${isDemo ? '?demo=true' : ''}`,
      {},
      isDemo
    )
      .then((res) => {
        setMessages(res.messages || []);
        setAiEnabled(res.ai_enabled);
      })
      .catch(() => {
        // non-blocking
      });
  }, [open, isDemo]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading]);

  const ask = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    const tempUser: ChatMessage = {
      id: `u-${Date.now()}`,
      role: 'user',
      content: trimmed,
    };
    setMessages((prev) => [...prev, tempUser]);
    setInput('');
    setLoading(true);
    try {
      const res = await apiRequest<{
        id?: string;
        answer: string;
        scope_line?: string | null;
        actions?: Array<{ label: string; view: ViewId }>;
        caveats?: string[];
        intent?: string;
        data_source?: string;
        engine?: string;
      }>(
        `/api/assistant/ask${isDemo ? '?demo=true' : ''}`,
        {
          method: 'POST',
          body: JSON.stringify({ question: trimmed, ...filters }),
        },
        isDemo
      );
      setMessages((prev) => [
        ...prev,
        {
          id: res.id || `a-${Date.now()}`,
          role: 'assistant',
          content: res.answer,
          metadata: {
            scope_line: res.scope_line,
            actions: res.actions,
            caveats: res.caveats,
            intent: res.intent,
            data_source: res.data_source,
            engine: res.engine,
          },
        },
      ]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: 'assistant',
          content: err.message || 'Could not compute an answer right now.',
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const clearHistory = async () => {
    try {
      await apiRequest(`/api/assistant/history${isDemo ? '?demo=true' : ''}`, { method: 'DELETE' }, isDemo);
      setMessages([]);
    } catch {
      // ignore
    }
  };

  if (!open) return null;

  return (
    <aside
      aria-label="Dashboard assistant"
      className="fixed inset-y-4 right-4 z-40 w-[calc(100vw-2rem)] sm:w-[400px] bg-[#1D1D1D] border border-[#2E2E2E] rounded-[28px] flex flex-col overflow-hidden"
    >
      {/* Header */}
      <div className="px-5 py-4 border-b border-[#2E2E2E] flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-9 h-9 rounded-full bg-[#B9F54F] text-[#050505] flex items-center justify-center shrink-0">
            <Bot className="w-5 h-5" />
          </div>
          <div className="min-w-0">
            <h2 className="font-display font-bold uppercase text-lg leading-none tracking-[0.04em]">Assistant</h2>
            <p className="text-[11px] text-[#8C8C8C] mt-1 truncate">
              {isDemo ? 'Synthetic demo scope' : 'Workspace-scoped'} · {aiEnabled ? 'LLM + deterministic' : 'Deterministic only'}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            title="Clear chat history"
            aria-label="Clear chat history"
            onClick={clearHistory}
            className="w-9 h-9 rounded-full hover:bg-[#262626] flex items-center justify-center text-[#8C8C8C] hover:text-[#FF9B2F]"
          >
            <Trash2 className="w-4 h-4" />
          </button>
          <button
            type="button"
            aria-label="Close assistant"
            onClick={onClose}
            className="w-9 h-9 rounded-full hover:bg-[#262626] flex items-center justify-center text-[#8C8C8C] hover:text-white"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
      </div>

      {/* Messages */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && (
          <div className="space-y-3">
            <div className="bg-[#050505]/70 border border-[#2E2E2E] rounded-2xl p-4 text-[13px] text-[#8C8C8C] leading-relaxed">
              <div className="flex items-center gap-1.5 text-white font-semibold mb-1">
                <Sparkles className="w-3.5 h-3.5 text-[#B9F54F]" /> Data-grounded helper
              </div>
              Ask about totals, top locations, segregation rules, forecast gating, flagged rows, or spreadsheet uploads. Answers never silently change your records or settings.
            </div>
            <div className="text-[11px] uppercase tracking-wider text-[#8C8C8C] px-1">Quick-start questions</div>
            <div className="flex flex-col gap-2">
              {QUICK_START_CHIPS.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  onClick={() => ask(chip)}
                  className="text-left text-[12px] px-3.5 py-2.5 rounded-2xl bg-[#262626] border border-[#2E2E2E] text-white/90 hover:border-[#B9F54F] transition-colors"
                >
                  {chip}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
            <div
              className={`max-w-[92%] rounded-2xl px-4 py-3 text-[13px] leading-relaxed whitespace-pre-line ${
                msg.role === 'user'
                  ? 'bg-[#B9F54F] text-[#050505] font-medium'
                  : 'bg-[#050505] border border-[#2E2E2E] text-white/95'
              }`}
            >
              {msg.content.replace(/\*\*(.*?)\*\*/g, '$1')}
            </div>

            {msg.role === 'assistant' && msg.metadata?.scope_line && (
              <div className="mt-1.5 px-2 text-[11px] text-[#8C8C8C] leading-snug">
                {msg.metadata.scope_line}
              </div>
            )}

            {msg.role === 'assistant' && msg.metadata?.caveats && msg.metadata.caveats.length > 0 && (
              <div className="mt-1 px-2 text-[11px] text-[#FF9B2F]">
                Note: {msg.metadata.caveats[0]}
              </div>
            )}

            {msg.role === 'assistant' && msg.metadata?.actions && msg.metadata.actions.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {msg.metadata.actions.map((act) => (
                  <button
                    key={`${msg.id}-${act.view}-${act.label}`}
                    type="button"
                    onClick={() => onNavigate(act.view)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-[#262626] border border-[#2E2E2E] text-[11px] font-semibold text-[#B9F54F] hover:border-[#B9F54F]"
                  >
                    {act.label}
                    <ArrowUpRight className="w-3 h-3" />
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="bg-[#050505] border border-[#2E2E2E] rounded-2xl px-4 py-3 text-[12px] text-[#8C8C8C] w-fit">
            Calculating from active dataset...
          </div>
        )}
      </div>

      {/* Input */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(input);
        }}
        className="p-3.5 border-t border-[#2E2E2E] bg-[#1D1D1D]"
      >
        <div className="flex items-center gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your records..."
            className="flex-1 h-11 px-4 rounded-full bg-[#050505] border border-[#2E2E2E] text-white text-[13px] placeholder:text-[#8C8C8C]"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            aria-label="Send question"
            className="w-11 h-11 rounded-full bg-[#B9F54F] text-[#050505] flex items-center justify-center shrink-0 disabled:opacity-40"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </form>
    </aside>
  );
};
