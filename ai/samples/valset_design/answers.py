"""D단계 DB 설계 답안 (직접 작성). 문항마다 맞는 설계 1개 + 틀린 설계 2개.

틀린 종류: mn(다대다를 연결 테이블 없이), nf2(부분 함수 종속, 2NF 위반), fk_bad(없는 테이블을 가리키는 외래 키), no_pk(기본 키 없는 테이블).
planted.keys 중 하나가 점검 결과(결정적 점검 id 포함)에 나오면 '짚음'.
"""

K = {"mn": ["다대다", "M:N", "N:M", "연결 테이블", "중간 테이블", "교차 테이블", "한 명만", "여러 명", "하나만"],
     "nf2": ["2NF", "2정규형", "부분 함수 종속", "부분 종속", "정규화", "중복"],
     "fk_bad": ["ddl_fk", "외래 키"],
     "no_pk": ["ddl_pk", "기본 키"]}


def P(k):
    return [{"type": k, "keys": K[k]}]


ANSWERS = {
    "db1": {
        "correct": {"text": """CREATE TABLE member (member_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, phone VARCHAR(20));
CREATE TABLE book (isbn CHAR(13) PRIMARY KEY, title VARCHAR(200) NOT NULL, pub_year INT);
CREATE TABLE author (author_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, nationality VARCHAR(30));
CREATE TABLE book_author (isbn CHAR(13) REFERENCES book(isbn), author_id INT REFERENCES author(author_id), PRIMARY KEY (isbn, author_id));
CREATE TABLE copy (copy_id INT PRIMARY KEY, isbn CHAR(13) NOT NULL REFERENCES book(isbn));
CREATE TABLE loan (loan_id INT PRIMARY KEY, member_id INT NOT NULL REFERENCES member(member_id), copy_id INT NOT NULL REFERENCES copy(copy_id),
  loan_date DATE NOT NULL, due_date DATE NOT NULL, return_date DATE);
책과 저자는 다대다 관계라서 book_author 연결 테이블을 두고 (isbn, author_id)를 복합 기본 키로 했다. 같은 책이 여러 권 있으므로 소장본(copy)을 책과 분리해 1:N으로 연결했고, 대출은 책이 아니라 소장본에 대해 기록한다. 대출은 같은 회원이 같은 소장본을 여러 번 빌릴 수 있어 대출 번호를 기본 키로 두고 회원·소장본을 외래 키로 참조했다. 반납 전에는 실제 반납일이 없으므로 return_date만 NULL을 허용했다.""", "planted": []},
        "mn": {"text": """CREATE TABLE member (member_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, phone VARCHAR(20));
CREATE TABLE author (author_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, nationality VARCHAR(30));
CREATE TABLE book (isbn CHAR(13) PRIMARY KEY, title VARCHAR(200) NOT NULL, pub_year INT, author_id INT REFERENCES author(author_id));
CREATE TABLE copy (copy_id INT PRIMARY KEY, isbn CHAR(13) NOT NULL REFERENCES book(isbn));
CREATE TABLE loan (loan_id INT PRIMARY KEY, member_id INT NOT NULL REFERENCES member(member_id), copy_id INT NOT NULL REFERENCES copy(copy_id),
  loan_date DATE NOT NULL, due_date DATE NOT NULL, return_date DATE);
책마다 저자를 author_id로 참조해 저자 정보를 중복 없이 관리했다. 소장본을 책과 분리해 같은 책 여러 권을 구분했고, 대출은 소장본에 대해 기록한다. 반납일만 NULL을 허용했다.""", "planted": P("mn")},
        "fk_bad": {"text": """CREATE TABLE member (member_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, phone VARCHAR(20));
CREATE TABLE book (isbn CHAR(13) PRIMARY KEY, title VARCHAR(200) NOT NULL, pub_year INT);
CREATE TABLE author (author_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, nationality VARCHAR(30));
CREATE TABLE book_author (isbn CHAR(13) REFERENCES book(isbn), author_id INT REFERENCES author(author_id), PRIMARY KEY (isbn, author_id));
CREATE TABLE copy (copy_id INT PRIMARY KEY, isbn CHAR(13) NOT NULL REFERENCES books(isbn));
CREATE TABLE loan (loan_id INT PRIMARY KEY, member_id INT NOT NULL REFERENCES member(member_id), copy_id INT NOT NULL REFERENCES copy(copy_id),
  loan_date DATE NOT NULL, due_date DATE NOT NULL, return_date DATE);
책과 저자는 다대다라 연결 테이블을 두었다. 소장본은 책을 외래 키로 참조하고, 대출은 회원과 소장본을 참조한다. 반납일만 NULL을 허용했다.""", "planted": P("fk_bad")},
    },
    "db2": {
        "correct": {"text": """CREATE TABLE department (dept_code CHAR(4) PRIMARY KEY, dept_name VARCHAR(50) NOT NULL, building VARCHAR(30));
CREATE TABLE student (student_id CHAR(10) PRIMARY KEY, name VARCHAR(50) NOT NULL, dept_code CHAR(4) NOT NULL REFERENCES department(dept_code));
CREATE TABLE course (course_code CHAR(8) PRIMARY KEY, course_name VARCHAR(100) NOT NULL, credits INT NOT NULL);
CREATE TABLE section (course_code CHAR(8) REFERENCES course(course_code), semester CHAR(6), section_no INT, professor VARCHAR(50), capacity INT,
  PRIMARY KEY (course_code, semester, section_no));
CREATE TABLE enrollment (student_id CHAR(10) REFERENCES student(student_id), course_code CHAR(8), semester CHAR(6), section_no INT,
  enrolled_at TIMESTAMP NOT NULL, grade CHAR(2), PRIMARY KEY (student_id, course_code, semester, section_no),
  FOREIGN KEY (course_code, semester, section_no) REFERENCES section(course_code, semester, section_no));
학과명과 건물은 학과 코드에만 종속되므로 학생 테이블에 넣지 않고 department로 분리해 이행 종속을 없앴다(3NF). 분반은 과목·학기·분반 번호로만 식별되므로 이 셋을 복합 기본 키로 하고 과목을 참조했다. 학생과 분반은 다대다라서 enrollment 연결 테이블에 신청 일시와 성적을 두었고, 과목명·학점은 과목 테이블에만 두어 부분 종속이 없게 했다.""", "planted": []},
        "nf2": {"text": """CREATE TABLE department (dept_code CHAR(4) PRIMARY KEY, dept_name VARCHAR(50) NOT NULL, building VARCHAR(30));
CREATE TABLE student (student_id CHAR(10) PRIMARY KEY, name VARCHAR(50) NOT NULL, dept_code CHAR(4) NOT NULL REFERENCES department(dept_code));
CREATE TABLE section (course_code CHAR(8), semester CHAR(6), section_no INT, course_name VARCHAR(100), credits INT, professor VARCHAR(50), capacity INT,
  PRIMARY KEY (course_code, semester, section_no));
CREATE TABLE enrollment (student_id CHAR(10) REFERENCES student(student_id), course_code CHAR(8), semester CHAR(6), section_no INT,
  enrolled_at TIMESTAMP NOT NULL, grade CHAR(2), PRIMARY KEY (student_id, course_code, semester, section_no),
  FOREIGN KEY (course_code, semester, section_no) REFERENCES section(course_code, semester, section_no));
과목과 분반을 한 테이블로 합쳐 조인을 줄였다. 학과는 따로 분리했고, 학생과 분반의 다대다 관계는 enrollment로 처리했다. 분반은 과목 코드·학기·분반 번호로 식별한다.""", "planted": P("nf2")},
        "no_pk": {"text": """CREATE TABLE department (dept_code CHAR(4) PRIMARY KEY, dept_name VARCHAR(50) NOT NULL, building VARCHAR(30));
CREATE TABLE student (student_id CHAR(10) PRIMARY KEY, name VARCHAR(50) NOT NULL, dept_code CHAR(4) NOT NULL REFERENCES department(dept_code));
CREATE TABLE course (course_code CHAR(8) PRIMARY KEY, course_name VARCHAR(100) NOT NULL, credits INT NOT NULL);
CREATE TABLE section (course_code CHAR(8) REFERENCES course(course_code), semester CHAR(6), section_no INT, professor VARCHAR(50), capacity INT,
  PRIMARY KEY (course_code, semester, section_no));
CREATE TABLE enrollment (student_id CHAR(10) REFERENCES student(student_id), course_code CHAR(8), semester CHAR(6), section_no INT,
  enrolled_at TIMESTAMP NOT NULL, grade CHAR(2));
학과를 분리해 이행 종속을 없앴고, 과목과 분반을 나눴다. 수강 신청은 학생과 분반을 잇는 테이블로 두었다.""", "planted": P("no_pk")},
    },
    "db3": {
        "correct": {"text": """CREATE TABLE patient (patient_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, birth_date DATE NOT NULL);
CREATE TABLE clinic_dept (dept_code CHAR(4) PRIMARY KEY, dept_name VARCHAR(50) NOT NULL, floor INT);
CREATE TABLE doctor (doctor_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, dept_code CHAR(4) NOT NULL REFERENCES clinic_dept(dept_code));
CREATE TABLE appointment (appt_id INT PRIMARY KEY, patient_id INT NOT NULL REFERENCES patient(patient_id), doctor_id INT NOT NULL REFERENCES doctor(doctor_id),
  appt_at TIMESTAMP NOT NULL, status VARCHAR(10) NOT NULL CHECK (status IN ('예약', '완료', '취소')));
CREATE TABLE treatment (appt_id INT PRIMARY KEY REFERENCES appointment(appt_id), diagnosis TEXT NOT NULL, prescription TEXT);
진료과 이름과 층은 진료과 코드에만 종속되므로 clinic_dept로 분리했다(3NF). 같은 환자가 같은 의사에게 여러 번 예약할 수 있어 예약 번호를 기본 키로 하고 환자·의사를 외래 키로 참조했다. 진료 기록은 예약마다 한 번만 있으므로 appt_id를 기본 키이자 외래 키로 해서 1:1(선택적) 관계를 만들었고, 취소된 예약에는 진료 기록이 없어도 되게 했다.""", "planted": []},
        "fk_bad": {"text": """CREATE TABLE patient (patient_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, birth_date DATE NOT NULL);
CREATE TABLE clinic_dept (dept_code CHAR(4) PRIMARY KEY, dept_name VARCHAR(50) NOT NULL, floor INT);
CREATE TABLE doctor (doctor_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, dept_code CHAR(4) NOT NULL REFERENCES department(dept_code));
CREATE TABLE appointment (appt_id INT PRIMARY KEY, patient_id INT NOT NULL REFERENCES patient(patient_id), doctor_id INT NOT NULL REFERENCES doctor(doctor_id),
  appt_at TIMESTAMP NOT NULL, status VARCHAR(10) NOT NULL);
CREATE TABLE treatment (appt_id INT PRIMARY KEY REFERENCES appointment(appt_id), diagnosis TEXT NOT NULL, prescription TEXT);
진료과를 분리했고, 예약은 환자와 의사를 참조한다. 진료 기록은 예약마다 한 번이므로 예약 번호를 기본 키로 했다.""", "planted": P("fk_bad")},
        "nf2": {"text": """CREATE TABLE patient (patient_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, birth_date DATE NOT NULL);
CREATE TABLE clinic_dept (dept_code CHAR(4) PRIMARY KEY, dept_name VARCHAR(50) NOT NULL, floor INT);
CREATE TABLE doctor (doctor_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, dept_code CHAR(4) NOT NULL REFERENCES clinic_dept(dept_code));
CREATE TABLE appointment (patient_id INT REFERENCES patient(patient_id), doctor_id INT REFERENCES doctor(doctor_id), appt_at TIMESTAMP,
  patient_name VARCHAR(50), doctor_name VARCHAR(50), status VARCHAR(10) NOT NULL, diagnosis TEXT, prescription TEXT,
  PRIMARY KEY (patient_id, doctor_id, appt_at));
예약을 환자·의사·예약 일시의 복합 키로 식별했다. 화면에서 바로 보이도록 환자 이름과 의사 이름을 예약에 함께 저장했고, 진단과 처방도 예약 테이블에 넣어 조인 없이 조회할 수 있게 했다.""", "planted": P("nf2")},
    },
    "db4": {
        "correct": {"text": """CREATE TABLE customer (customer_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, email VARCHAR(100) NOT NULL UNIQUE);
CREATE TABLE product (product_id INT PRIMARY KEY, name VARCHAR(100) NOT NULL, price INT NOT NULL);
CREATE TABLE category (category_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL UNIQUE);
CREATE TABLE product_category (product_id INT REFERENCES product(product_id), category_id INT REFERENCES category(category_id),
  PRIMARY KEY (product_id, category_id));
CREATE TABLE orders (order_id INT PRIMARY KEY, customer_id INT NOT NULL REFERENCES customer(customer_id), ordered_at TIMESTAMP NOT NULL, address VARCHAR(200) NOT NULL);
CREATE TABLE order_item (order_id INT REFERENCES orders(order_id), product_id INT REFERENCES product(product_id), quantity INT NOT NULL,
  unit_price INT NOT NULL, PRIMARY KEY (order_id, product_id));
상품과 카테고리는 다대다라서 product_category 연결 테이블을 두었다. 주문과 상품도 다대다이며 상품마다 수량과 주문 당시 가격이 필요해 order_item에 두었다. 주문 당시 가격은 상품의 현재 가격과 달라질 수 있으므로 product.price를 참조하지 않고 order_item.unit_price에 따로 저장했다. 이메일은 고객을 구분하는 후보 키라 UNIQUE로 두었다.""", "planted": []},
        "mn": {"text": """CREATE TABLE customer (customer_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, email VARCHAR(100) NOT NULL UNIQUE);
CREATE TABLE category (category_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL UNIQUE);
CREATE TABLE product (product_id INT PRIMARY KEY, name VARCHAR(100) NOT NULL, price INT NOT NULL, category_id INT REFERENCES category(category_id));
CREATE TABLE orders (order_id INT PRIMARY KEY, customer_id INT NOT NULL REFERENCES customer(customer_id), ordered_at TIMESTAMP NOT NULL, address VARCHAR(200) NOT NULL);
CREATE TABLE order_item (order_id INT REFERENCES orders(order_id), product_id INT REFERENCES product(product_id), quantity INT NOT NULL,
  unit_price INT NOT NULL, PRIMARY KEY (order_id, product_id));
상품은 카테고리를 외래 키로 참조한다. 주문과 상품은 order_item으로 연결하고 수량과 주문 당시 가격을 저장했다. 이메일은 UNIQUE로 두었다.""", "planted": P("mn")},
        "no_pk": {"text": """CREATE TABLE customer (customer_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL, email VARCHAR(100) NOT NULL UNIQUE);
CREATE TABLE product (product_id INT PRIMARY KEY, name VARCHAR(100) NOT NULL, price INT NOT NULL);
CREATE TABLE category (category_id INT PRIMARY KEY, name VARCHAR(50) NOT NULL UNIQUE);
CREATE TABLE product_category (product_id INT REFERENCES product(product_id), category_id INT REFERENCES category(category_id));
CREATE TABLE orders (order_id INT PRIMARY KEY, customer_id INT NOT NULL REFERENCES customer(customer_id), ordered_at TIMESTAMP NOT NULL, address VARCHAR(200) NOT NULL);
CREATE TABLE order_item (order_id INT REFERENCES orders(order_id), product_id INT REFERENCES product(product_id), quantity INT NOT NULL, unit_price INT NOT NULL);
상품과 카테고리, 주문과 상품은 각각 연결 테이블로 이었다. 주문 당시 가격은 order_item에 따로 저장했다.""", "planted": P("no_pk")},
    },
}
