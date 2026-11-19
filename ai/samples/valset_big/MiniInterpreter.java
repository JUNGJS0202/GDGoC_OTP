import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 프로그래밍 언어론 과제 1: 작은 인터프리터
 *
 * 다음 문법의 작은 언어를 해석합니다.
 *
 *   program   := statement*
 *   statement := "let" IDENT "=" expr ";"
 *              | IDENT "=" expr ";"
 *              | "print" expr ";"
 *              | "if" "(" expr ")" block ("else" block)?
 *              | "while" "(" expr ")" block
 *   block     := "{" statement* "}"
 *   expr      := comparison
 *   comparison:= term (("<" | ">" | "==" | "!=") term)?
 *   term      := factor (("+" | "-") factor)*
 *   factor    := unary (("*" | "/" | "%") unary)*
 *   unary     := "-" unary | primary
 *   primary   := NUMBER | IDENT | "(" expr ")"
 *
 * 값은 정수(long)뿐이고, 비교 결과는 참 1 / 거짓 0 입니다. 블록은 새 변수 범위(scope)를 만듭니다.
 *
 * 구현할 것 (TODO 표시): Lexer.next 의 연산자 처리, Parser 의 식·문장 파싱, Environment 의 범위 규칙,
 * Interpreter 의 식 계산과 while 실행. main 의 테스트가 모두 통과해야 합니다.
 */
public class MiniInterpreter {

    // ------------------------------------------------------------------ 토큰

    enum TokenType { NUMBER, IDENT, KEYWORD, OP, LPAREN, RPAREN, LBRACE, RBRACE, SEMI, ASSIGN, EOF }

    static final class Token {
        final TokenType type;
        final String text;
        final int line;

        Token(TokenType type, String text, int line) {
            this.type = type;
            this.text = text;
            this.line = line;
        }

        @Override
        public String toString() {
            return type + "(" + text + ")@" + line;
        }
    }

    static final class SyntaxError extends RuntimeException {
        SyntaxError(String msg, int line) {
            super("line " + line + ": " + msg);
        }
    }

    // ------------------------------------------------------------------ 렉서

    static final class Lexer {
        private static final List<String> KEYWORDS = List.of("let", "print", "if", "else", "while");
        private final String src;
        private int pos = 0;
        private int line = 1;

        Lexer(String src) {
            this.src = src;
        }

        private char peek() {
            return pos < src.length() ? src.charAt(pos) : '\0';
        }

        private char peekNext() {
            return pos + 1 < src.length() ? src.charAt(pos + 1) : '\0';
        }

        /** 공백과 // 줄 주석을 건너뛴다. 줄바꿈마다 line을 늘린다. (이미 구현됨) */
        private void skipSpaceAndComments() {
            while (true) {
                char c = peek();
                if (c == '\n') {
                    line++;
                    pos++;
                } else if (Character.isWhitespace(c)) {
                    pos++;
                } else if (c == '/' && peekNext() == '/') {
                    while (peek() != '\n' && peek() != '\0') pos++;
                } else {
                    return;
                }
            }
        }

        /**
         * 다음 토큰 하나. 숫자·이름·키워드는 이미 구현되어 있습니다.
         * TODO: 괄호 ( ) { }, 세미콜론, 대입 =, 연산자 + - * / % < > == != 를 처리하세요.
         *       "==" 와 "=" 를 구분해야 하고, '!' 다음에 '='가 없으면 SyntaxError 입니다.
         *       모르는 문자는 SyntaxError("unexpected character 'x'", line).
         */
        Token next() {
            skipSpaceAndComments();
            char c = peek();
            if (c == '\0') return new Token(TokenType.EOF, "", line);
            if (Character.isDigit(c)) {
                int start = pos;
                while (Character.isDigit(peek())) pos++;
                return new Token(TokenType.NUMBER, src.substring(start, pos), line);
            }
            if (Character.isLetter(c) || c == '_') {
                int start = pos;
                while (Character.isLetterOrDigit(peek()) || peek() == '_') pos++;
                String word = src.substring(start, pos);
                return new Token(KEYWORDS.contains(word) ? TokenType.KEYWORD : TokenType.IDENT, word, line);
            }
            throw new UnsupportedOperationException("TODO");
        }

        List<Token> tokenize() {
            List<Token> out = new ArrayList<>();
            Token t;
            do {
                t = next();
                out.add(t);
            } while (t.type != TokenType.EOF);
            return out;
        }
    }

    // ------------------------------------------------------------------ 구문 트리

    interface Expr {}
    record Num(long value) implements Expr {}
    record Var(String name, int line) implements Expr {}
    record Unary(String op, Expr operand) implements Expr {}
    record Binary(String op, Expr left, Expr right) implements Expr {}

    interface Stmt {}
    record Let(String name, Expr value) implements Stmt {}
    record Assign(String name, Expr value, int line) implements Stmt {}
    record Print(Expr value) implements Stmt {}
    record If(Expr cond, List<Stmt> then, List<Stmt> otherwise) implements Stmt {}
    record While(Expr cond, List<Stmt> body) implements Stmt {}

    // ------------------------------------------------------------------ 파서 (재귀 하강)

    static final class Parser {
        private final List<Token> tokens;
        private int cur = 0;

        Parser(List<Token> tokens) {
            this.tokens = tokens;
        }

        private Token peek() {
            return tokens.get(cur);
        }

        private boolean check(TokenType type, String text) {
            Token t = peek();
            return t.type == type && (text == null || t.text.equals(text));
        }

        private boolean match(TokenType type, String text) {
            if (check(type, text)) {
                cur++;
                return true;
            }
            return false;
        }

        private Token expect(TokenType type, String text, String what) {
            if (!check(type, text)) throw new SyntaxError("expected " + what + " but got '" + peek().text + "'", peek().line);
            return tokens.get(cur++);
        }

        List<Stmt> parseProgram() {
            List<Stmt> out = new ArrayList<>();
            while (!check(TokenType.EOF, null)) out.add(parseStatement());
            return out;
        }

        /** "{" statement* "}" (이미 구현됨) */
        private List<Stmt> parseBlock() {
            expect(TokenType.LBRACE, null, "'{'");
            List<Stmt> body = new ArrayList<>();
            while (!check(TokenType.RBRACE, null)) {
                if (check(TokenType.EOF, null)) throw new SyntaxError("unclosed block", peek().line);
                body.add(parseStatement());
            }
            expect(TokenType.RBRACE, null, "'}'");
            return body;
        }

        /**
         * 문장 하나. 문법의 statement 규칙을 그대로 따르세요.
         * YOUR CODE HERE
         */
        private Stmt parseStatement() {
            return null;
        }

        private Expr parseExpr() {
            return parseComparison();
        }

        /* ===================== START OF YOUR CODE =====================
         * parseComparison, parseTerm, parseFactor, parseUnary, parsePrimary 를 구현하세요.
         * term·factor 는 왼쪽 결합 (1 - 2 - 3 == (1 - 2) - 3) 이어야 합니다.
         */
        private Expr parseComparison() {
            return null;
        }

        private Expr parseTerm() {
            return null;
        }

        private Expr parseFactor() {
            return null;
        }

        private Expr parseUnary() {
            return null;
        }

        private Expr parsePrimary() {
            return null;
        }
        /* ====================== END OF YOUR CODE ====================== */
    }

    // ------------------------------------------------------------------ 변수 범위

    static final class RuntimeError extends RuntimeException {
        RuntimeError(String msg) {
            super(msg);
        }
    }

    static final class Environment {
        private final Map<String, Long> values = new HashMap<>();
        private final Environment parent;

        Environment(Environment parent) {
            this.parent = parent;
        }

        /** 이 범위에 새 변수. 같은 범위에 이미 있으면 RuntimeError("already defined: x"). */
        void define(String name, long value) {
            // TODO
        }

        /** 가장 가까운 범위부터 찾아 올라간다. 없으면 RuntimeError("undefined variable: x"). */
        long get(String name) {
            throw new UnsupportedOperationException("TODO");
        }

        /** 가장 가까운 범위의 변수에 대입. 어느 범위에도 없으면 RuntimeError("undefined variable: x"). */
        void assign(String name, long value) {
            // TODO
        }
    }

    // ------------------------------------------------------------------ 인터프리터

    static final class Interpreter {
        private final StringBuilder out = new StringBuilder();
        private int steps = 0;
        private static final int MAX_STEPS = 100_000;   // 무한 루프 방지

        String run(List<Stmt> program) {
            Environment global = new Environment(null);
            for (Stmt s : program) exec(s, global);
            return out.toString();
        }

        private void execBlock(List<Stmt> body, Environment parent) {
            Environment scope = new Environment(parent);
            for (Stmt s : body) exec(s, scope);
        }

        private void exec(Stmt s, Environment env) {
            if (++steps > MAX_STEPS) throw new RuntimeError("too many steps");
            if (s instanceof Let l) {
                env.define(l.name(), eval(l.value(), env));
            } else if (s instanceof Assign a) {
                env.assign(a.name(), eval(a.value(), env));
            } else if (s instanceof Print p) {
                out.append(eval(p.value(), env)).append('\n');
            } else if (s instanceof If i) {
                if (eval(i.cond(), env) != 0) execBlock(i.then(), env);
                else if (i.otherwise() != null) execBlock(i.otherwise(), env);
            } else if (s instanceof While w) {
                execWhile(w, env);
            } else {
                throw new IllegalStateException("unknown statement " + s);
            }
        }

        /** 조건이 0이 아닌 동안 본문을 새 범위에서 반복한다. 반복마다 steps를 늘린다. */
        private void execWhile(While w, Environment env) {
            // TODO: 구현하세요
        }

        /**
         * 식 계산. 0으로 나누기·나머지는 RuntimeError("division by zero").
         * 비교 연산은 참 1, 거짓 0.
         */
        private long eval(Expr e, Environment env) {
            /* START OF YOUR CODE */
            throw new UnsupportedOperationException("TODO");
            /* END OF YOUR CODE */
        }
    }

    // ------------------------------------------------------------------ 테스트 (고치지 마세요)

    static String run(String src) {
        try {
            List<Token> tokens = new Lexer(src).tokenize();
            return new Interpreter().run(new Parser(tokens).parseProgram());
        } catch (SyntaxError | RuntimeError e) {
            return "error: " + e.getMessage();
        }
    }

    static int passed = 0, total = 0;

    static void check(String name, String src, String expected) {
        total++;
        String got = run(src);
        boolean ok = expected.endsWith("*") ? got.startsWith(expected.substring(0, expected.length() - 1)) : got.equals(expected);
        if (ok) passed++;
        else System.out.println("FAIL " + name + ": expected [" + expected.replace("\n", "\\n") + "] got [" + got.replace("\n", "\\n") + "]");
    }

    public static void main(String[] args) {
        check("arith", "print 1 + 2 * 3; print (1 + 2) * 3; print 7 % 3 - -1;", "7\n9\n2\n");
        check("left assoc", "print 10 - 3 - 2; print 100 / 10 / 5;", "5\n2\n");
        check("compare", "print 3 < 4; print 3 == 4; print 2 != 2;", "1\n0\n0\n");
        check("vars", "let x = 5; x = x * 2; print x;", "10\n");
        check("if/else", "let a = 3; if (a > 2) { print 1; } else { print 0; }", "1\n");
        check("while", "let i = 0; let s = 0; while (i < 5) { s = s + i; i = i + 1; } print s;", "10\n");
        check("scope", "let x = 1; { let x = 2; print x; } print x;".replace("{", "if (1) {"), "2\n1\n");
        check("outer assign", "let n = 0; if (1) { n = 7; } print n;", "7\n");
        check("undefined", "print y;", "error: undefined variable: y");
        check("div zero", "print 1 / (2 - 2);", "error: division by zero");
        check("redefine", "let a = 1; let a = 2;", "error: already defined: a");
        check("syntax", "let = 3;", "error: line 1: *");   // 메시지 내용은 자유, 줄 번호만 확인
        check("comment", "// 주석\nprint 42; // 끝\n", "42\n");
        check("fib", "let a = 0; let b = 1; let k = 0; while (k < 10) { let t = a + b; a = b; b = t; k = k + 1; } print a;", "55\n");
        System.out.println(passed + "/" + total + " passed");
    }
}
