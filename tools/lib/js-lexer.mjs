// A small JavaScript / TypeScript tokenizer for the build and the purity check.
// It knows enough to skip comments, read string, template and regular-expression
// literals, and report numbers and identifiers with their line numbers. It is not
// a parser: a "/" is read as a regular expression or a division from the previous
// token, which is correct for ordinary code but not for every corner of the grammar.

/**
 * @typedef {'ident' | 'number' | 'string' | 'template' | 'regex' | 'punct'} TokenType
 * @typedef {{
 *   type: TokenType,
 *   value: string,     // source text of the token (for strings: the raw text between the quotes)
 *   start: number,     // offset of the first character (for strings: the opening quote)
 *   end: number,       // offset after the last character
 *   line: number,      // 1-based line of the first character
 *   opensExpression?: boolean, // template chunk that ends with "${"
 * }} Token
 */

const KEYWORDS_BEFORE_EXPRESSION = new Set([
  'return', 'typeof', 'instanceof', 'in', 'of', 'new', 'delete', 'void',
  'throw', 'case', 'do', 'else', 'yield', 'await',
]);

const MULTI_CHAR_PUNCTUATORS = ['...', '?.'];

const IDENT_START = /[\p{ID_Start}$_]/u;
const IDENT_PART = /[\p{ID_Continue}$‌‍]/u;
const DIGIT = /[0-9]/;

/**
 * @param {string} source
 * @returns {Token[]}
 */
export function tokenize(source) {
  return new Lexer(source).run();
}

class Lexer {
  /** @param {string} source */
  constructor(source) {
    this.source = source;
    this.pos = 0;
    this.line = 1;
    /** @type {Token[]} */
    this.tokens = [];
    // One entry per open template substitution "${": the number of "{" opened inside it.
    /** @type {number[]} */
    this.templateBraceDepth = [];
  }

  run() {
    const src = this.source;
    while (this.pos < src.length) {
      const ch = src[this.pos];
      const next = src[this.pos + 1];
      if (ch === '\n') {
        this.line += 1;
        this.pos += 1;
      } else if (/\s/.test(ch)) {
        this.pos += 1;
      } else if (ch === '/' && next === '/') {
        this.skipLineComment();
      } else if (ch === '/' && next === '*') {
        this.skipBlockComment();
      } else if (ch === '"' || ch === "'") {
        this.readString(ch);
      } else if (ch === '`') {
        this.pos += 1;
        this.readTemplateChunk(this.pos - 1);
      } else if (ch === '}' && this.templateBraceDepth.length > 0 && this.templateBraceDepth.at(-1) === 0) {
        this.templateBraceDepth.pop();
        this.pos += 1;
        this.readTemplateChunk(this.pos - 1);
      } else if (IDENT_START.test(ch) || ch === '\\') {
        this.readIdentifier();
      } else if (DIGIT.test(ch) || (ch === '.' && next !== undefined && DIGIT.test(next))) {
        this.readNumber();
      } else if (ch === '/' && this.regexAllowed()) {
        this.readRegex();
      } else {
        this.readPunctuator();
      }
    }
    if (this.templateBraceDepth.length > 0) {
      throw new Error(`line ${this.line}: unterminated template literal`);
    }
    return this.tokens;
  }

  /** @param {TokenType} type @param {string} value @param {number} start @param {number} line */
  push(type, value, start, line, extra = {}) {
    this.tokens.push({ type, value, start, end: this.pos, line, ...extra });
  }

  skipLineComment() {
    const end = this.source.indexOf('\n', this.pos);
    this.pos = end === -1 ? this.source.length : end;
  }

  skipBlockComment() {
    const startLine = this.line;
    const end = this.source.indexOf('*/', this.pos + 2);
    if (end === -1) throw new Error(`line ${startLine}: unterminated block comment`);
    this.countNewlines(this.pos, end);
    this.pos = end + 2;
  }

  /** @param {number} from @param {number} to */
  countNewlines(from, to) {
    for (let i = from; i < to; i += 1) {
      if (this.source[i] === '\n') this.line += 1;
    }
  }

  /** @param {string} quote */
  readString(quote) {
    const start = this.pos;
    const startLine = this.line;
    this.pos += 1;
    while (true) {
      const ch = this.source[this.pos];
      if (ch === undefined || ch === '\n') {
        throw new Error(`line ${startLine}: unterminated string literal`);
      }
      if (ch === '\\') {
        // A backslash before a newline continues the string on the next line.
        if (this.source[this.pos + 1] === '\n') this.line += 1;
        this.pos += 2;
      } else if (ch === quote) {
        this.pos += 1;
        break;
      } else {
        this.pos += 1;
      }
    }
    this.push('string', this.source.slice(start + 1, this.pos - 1), start, startLine);
  }

  /** Reads template text from this.pos up to the closing "`" or the next "${". @param {number} start */
  readTemplateChunk(start) {
    const startLine = this.line;
    while (true) {
      const ch = this.source[this.pos];
      if (ch === undefined) throw new Error(`line ${startLine}: unterminated template literal`);
      if (ch === '\\') {
        if (this.source[this.pos + 1] === '\n') this.line += 1;
        this.pos += 2;
      } else if (ch === '`') {
        this.pos += 1;
        this.push('template', this.source.slice(start, this.pos), start, startLine, { opensExpression: false });
        return;
      } else if (ch === '$' && this.source[this.pos + 1] === '{') {
        this.pos += 2;
        this.templateBraceDepth.push(0);
        this.push('template', this.source.slice(start, this.pos), start, startLine, { opensExpression: true });
        return;
      } else {
        if (ch === '\n') this.line += 1;
        this.pos += 1;
      }
    }
  }

  readIdentifier() {
    const start = this.pos;
    while (this.pos < this.source.length) {
      const ch = this.source[this.pos];
      if (ch === '\\') {
        // Unicode escape inside an identifier, e.g. a.
        const match = /^\\u(\{[0-9a-fA-F]+\}|[0-9a-fA-F]{4})/.exec(this.source.slice(this.pos));
        if (match === null) throw new Error(`line ${this.line}: invalid escape in identifier`);
        this.pos += match[0].length;
      } else if (IDENT_PART.test(ch)) {
        this.pos += 1;
      } else {
        break;
      }
    }
    this.push('ident', this.source.slice(start, this.pos), start, this.line);
  }

  readNumber() {
    const rest = this.source.slice(this.pos);
    const match =
      /^0[xX][0-9a-fA-F_]+n?/.exec(rest) ??
      /^0[oO][0-7_]+n?/.exec(rest) ??
      /^0[bB][01_]+n?/.exec(rest) ??
      /^(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9][0-9_]*)(?:[eE][+-]?[0-9_]+)?n?/.exec(rest);
    if (match === null) throw new Error(`line ${this.line}: invalid numeric literal`);
    const start = this.pos;
    this.pos += match[0].length;
    this.push('number', match[0], start, this.line);
  }

  regexAllowed() {
    const prev = this.tokens.at(-1);
    if (prev === undefined) return true;
    switch (prev.type) {
      case 'number':
      case 'string':
      case 'regex':
        return false;
      case 'template':
        return prev.opensExpression === true;
      case 'ident':
        return KEYWORDS_BEFORE_EXPRESSION.has(prev.value);
      case 'punct':
        return prev.value !== ')' && prev.value !== ']' && prev.value !== '}';
    }
  }

  readRegex() {
    const start = this.pos;
    const startLine = this.line;
    let inClass = false;
    this.pos += 1;
    while (true) {
      const ch = this.source[this.pos];
      if (ch === undefined || ch === '\n') {
        throw new Error(`line ${startLine}: unterminated regular expression`);
      }
      if (ch === '\\') {
        this.pos += 2;
        continue;
      }
      this.pos += 1;
      if (ch === '[') inClass = true;
      else if (ch === ']') inClass = false;
      else if (ch === '/' && !inClass) break;
    }
    while (this.pos < this.source.length && IDENT_PART.test(this.source[this.pos])) this.pos += 1;
    this.push('regex', this.source.slice(start, this.pos), start, startLine);
  }

  readPunctuator() {
    const start = this.pos;
    let value = MULTI_CHAR_PUNCTUATORS.find((p) => this.source.startsWith(p, this.pos));
    // "a ?.5 : b" is a conditional followed by the number .5, not optional chaining.
    if (value === '?.' && DIGIT.test(this.source[this.pos + 2] ?? '')) value = undefined;
    value ??= this.source[this.pos];
    this.pos += value.length;
    if (this.templateBraceDepth.length > 0) {
      const top = this.templateBraceDepth.length - 1;
      if (value === '{') this.templateBraceDepth[top] += 1;
      else if (value === '}') this.templateBraceDepth[top] -= 1;
    }
    this.push('punct', value, start, this.line);
  }
}

/**
 * Finds module specifiers: `from '...'`, side-effect `import '...'` and `import('...')`.
 * Only string literals are found; a dynamic import with a computed argument is not.
 * @param {Token[]} tokens
 * @returns {{ token: Token, dynamic: boolean }[]}
 */
export function findModuleSpecifiers(tokens) {
  const found = [];
  for (let i = 0; i < tokens.length; i += 1) {
    const token = tokens[i];
    if (token.type !== 'string') continue;
    const prev = tokens[i - 1];
    const prevPrev = tokens[i - 2];
    if (prev === undefined || isPropertyName(tokens, i - 1)) continue;
    if (prev.type === 'ident' && (prev.value === 'from' || prev.value === 'import')) {
      found.push({ token, dynamic: false });
    } else if (prev.type === 'punct' && prev.value === '(' && prevPrev?.type === 'ident' && prevPrev.value === 'import') {
      found.push({ token, dynamic: true });
    }
  }
  return found;
}

/**
 * True when the token at `index` is a property name after "." or "?." (as in `obj.name`).
 * @param {Token[]} tokens
 * @param {number} index
 */
export function isPropertyName(tokens, index) {
  const prev = tokens[index - 1];
  return prev !== undefined && prev.type === 'punct' && (prev.value === '.' || prev.value === '?.');
}
