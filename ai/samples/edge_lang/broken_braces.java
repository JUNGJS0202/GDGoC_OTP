public class Broken {
    public int add(int a, int b) {
        return a + b;

    // TODO: 두 수의 곱
    public int mul(int a, int b) {
        throw new UnsupportedOperationException();
    }

    public static void main(String[] args {
        System.out.println(new Broken().add(1, 2));
    }
