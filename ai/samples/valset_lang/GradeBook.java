import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class GradeBook {
    private final Map<String, List<Integer>> scores = new HashMap<>();

    public void addScore(String student, int score) {
        if (score < 0 || score > 100) {
            throw new IllegalArgumentException("score must be 0..100");
        }
        scores.computeIfAbsent(student, k -> new ArrayList<>()).add(score);
    }

    // TODO: 학생의 평균 점수를 구하세요. 점수가 없으면 0.0을 돌려줍니다.
    public double average(String student) {
        return 0.0;
    }

    // TODO: 평균이 가장 높은 학생 이름을 돌려주세요. 동점이면 이름 사전순으로 앞선 학생.
    public String topStudent() {
        return null;
    }

    /**
     * 평균을 학점으로 바꾼다: 90 이상 A, 80 이상 B, 70 이상 C, 나머지 F.
     * YOUR CODE HERE
     */
    public static char letterGrade(double avg) {
        return 'F';
    }

    public static void main(String[] args) {
        GradeBook g = new GradeBook();
        g.addScore("kim", 90);
        g.addScore("kim", 80);
        g.addScore("lee", 95);
        System.out.println(g.average("kim") + " " + g.topStudent() + " " + letterGrade(g.average("lee")));
    }
}
