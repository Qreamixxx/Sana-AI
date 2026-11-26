// Talks to the local LLM through the Python server (/llm/chat), which forwards
// to any OpenAI-compatible endpoint (Ollama, LM Studio, llama.cpp, vLLM...).
import { problemText, answerText } from './problems.js';

const stripThinking = (t) => t.replace(/<think>[\s\S]*?(<\/think>|$)/g, '').trimStart();

export async function streamChat(messages, { model, onToken, signal } = {}) {
  const res = await fetch('/llm/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ messages, model }),
    signal,
  });
  if (!res.ok) {
    let msg = await res.text();
    try { msg = JSON.parse(msg).error; } catch {}
    throw new Error(msg || `HTTP ${res.status}`);
  }
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = '', full = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf('\n')) >= 0) {
      const line = buf.slice(0, i).trim();
      buf = buf.slice(i + 1);
      if (!line.startsWith('data:')) continue;
      const data = line.slice(5).trim();
      if (data === '[DONE]') continue;
      try {
        const j = JSON.parse(data);
        const t = j.choices?.[0]?.delta?.content;
        if (t) { full += t; onToken?.(stripThinking(full)); }
      } catch { /* ignore keep-alive / partial lines */ }
    }
  }
  return stripThinking(full);
}

const LANG_NAMES = { en: 'English', ru: 'Russian', kk: 'Kazakh' };

function systemPrompt(lang) {
  return [
    'You are a patient, encouraging math tutor for 15-year-old students practising PISA-style problems.',
    `Always reply in ${LANG_NAMES[lang] || 'English'}.`,
    'Keep replies short (under 120 words) and clear. Use plain text, no LaTeX; write powers as x² and roots as √.',
    'You will be given a VERIFIED solution computed by software. Trust it completely: never contradict it and never compute a different final answer.',
  ].join(' ');
}

export function excerptsBlock(excerpts) {
  if (!excerpts?.length) return '';
  return `\n\nTEXTBOOK EXCERPTS from the student's own textbooks. When relevant, explain with the same terms, formulas and methods as the textbook and cite it like [1]. Ignore excerpts that are not relevant. The verified solution above always wins.\n${
    excerpts.map((e, i) => `[${i + 1}] "${e.title}", page ${e.page}:\n${e.text.slice(0, 900)}`).join('\n\n')}`;
}

function grounding(problem, { reveal }) {
  return `PROBLEM:\n${problemText(problem)}\n\nVERIFIED SOLUTION (${reveal ? 'the student may see this' : 'SECRET - do not reveal the final answer'}):\n${problem.steps.join('\n')}\nFinal answer: ${answerText(problem)}`;
}

export function hintMessages(problem, lang, { wrongAnswer, hintNo, excerpts }) {
  return [
    { role: 'system', content: systemPrompt(lang) },
    { role: 'user', content: `${grounding(problem, { reveal: false })}${excerptsBlock(excerpts)}\n\n${wrongAnswer ? `The student answered "${wrongAnswer}", which is wrong. ` : ''}This is hint number ${hintNo}. Give ONE short hint that helps with the next step only${hintNo > 1 ? ', a bit more specific than before' : ''}. Do NOT state the final answer or the final number. End with a guiding question.` },
  ];
}

export function explainMessages(problem, lang, { studentAnswer, excerpts }) {
  return [
    { role: 'system', content: systemPrompt(lang) },
    { role: 'user', content: `${grounding(problem, { reveal: true })}${excerptsBlock(excerpts)}\n\nThe student answered "${studentAnswer || '(no answer)'}". Briefly say what mistake the student probably made (compare with the common mistakes if any), then walk through the verified solution step by step. Finish with one tip to remember for similar problems.` },
  ];
}

export function chatMessages(problem, lang, history, revealed, excerpts) {
  return [
    { role: 'system', content: `${systemPrompt(lang)} Use the Socratic method: guide with questions instead of giving the answer.${revealed ? '' : ' The student has not solved it yet, so do NOT reveal the final answer even if asked; give a hint instead.'}` },
    { role: 'user', content: `${grounding(problem, { reveal: revealed })}${excerptsBlock(excerpts)}\n\n(The student will now ask questions about this problem.)` },
    { role: 'assistant', content: 'Understood. I am ready to help.' },
    ...history.slice(-12).map(({ role, content }) => ({ role, content })),
  ];
}

export function bookMessages(question, lang, excerpts, history = []) {
  return [
    { role: 'system', content: `You are a helpful school assistant who answers questions using ONLY the student's textbooks. Always reply in ${LANG_NAMES[lang] || 'English'}, even if the textbook is in another language. Use plain text, no LaTeX. Be clear and short (under 180 words). Cite the excerpts you used like [1] or [2]. If the excerpts do not contain the answer, say that the textbooks do not cover it, and do not make an answer up.` },
    ...history.slice(-6).map(({ role, content }) => ({ role, content })),
    { role: 'user', content: `QUESTION: ${question}\n${excerpts.length ? excerptsBlock(excerpts) : '\n(No matching textbook pages were found.)'}` },
  ];
}
