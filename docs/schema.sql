-- 伴家同行 PostgreSQL 版資料表定義（由 db.py 自動建立，這份是 pg_dump --schema-only 匯出，供報告與口試參考）

-- Name: ai_logs; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.ai_logs (
    _id character varying(40) NOT NULL,
    user_id character varying(40) NOT NULL,
    question text NOT NULL,
    answer text NOT NULL,
    mode character varying(20),
    at timestamp without time zone NOT NULL
);

-- Name: alerts; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.alerts (
    _id character varying(40) NOT NULL,
    type character varying(20) NOT NULL,
    level character varying(10) NOT NULL,
    case_id character varying(40) NOT NULL,
    case_no character varying(20) NOT NULL,
    visit_id character varying(40),
    items jsonb NOT NULL,
    message text NOT NULL,
    by character varying(40) NOT NULL,
    created_at timestamp without time zone NOT NULL,
    due_at timestamp without time zone NOT NULL,
    status character varying(20) NOT NULL,
    ack_by character varying(40) NOT NULL,
    ack_at timestamp without time zone,
    ack_signature text,
    reported_to character varying(40),
    reported_at timestamp without time zone,
    report_note text,
    CONSTRAINT ck_alerts_status CHECK (((status)::text = ANY ((ARRAY['待簽收'::character varying, '已簽收'::character varying])::text[])))
);

-- Name: audit_logs; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.audit_logs (
    _id character varying(40) NOT NULL,
    user_id character varying(40),
    user_name character varying(40) NOT NULL,
    role character varying(20) NOT NULL,
    action character varying(40) NOT NULL,
    case_id character varying(40),
    case_no character varying(20),
    detail text,
    ip character varying(64),
    at timestamp without time zone NOT NULL
);

-- Name: case_contacts; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.case_contacts (
    id integer NOT NULL,
    case_id character varying(40) NOT NULL,
    pos integer NOT NULL,
    at timestamp without time zone NOT NULL,
    method character varying(20) NOT NULL,
    target character varying(40) NOT NULL,
    result character varying(20) NOT NULL,
    appointment character varying(16) NOT NULL,
    note text NOT NULL
);

-- Name: case_contacts_id_seq; Type: SEQUENCE; Schema: public; Owner: -

CREATE SEQUENCE public.case_contacts_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- Name: case_contacts_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -

ALTER SEQUENCE public.case_contacts_id_seq OWNED BY public.case_contacts.id;

-- Name: case_items; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.case_items (
    id integer NOT NULL,
    case_id character varying(40) NOT NULL,
    pos integer NOT NULL,
    item character varying(80) NOT NULL,
    note text NOT NULL
);

-- Name: case_items_id_seq; Type: SEQUENCE; Schema: public; Owner: -

CREATE SEQUENCE public.case_items_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- Name: case_items_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -

ALTER SEQUENCE public.case_items_id_seq OWNED BY public.case_items.id;

-- Name: case_members; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.case_members (
    id integer NOT NULL,
    case_id character varying(40) NOT NULL,
    pos integer NOT NULL,
    name character varying(40) NOT NULL,
    relation character varying(20) NOT NULL,
    birth date,
    is_target boolean NOT NULL,
    is_caregiver boolean NOT NULL
);

-- Name: case_members_id_seq; Type: SEQUENCE; Schema: public; Owner: -

CREATE SEQUENCE public.case_members_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- Name: case_members_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -

ALTER SEQUENCE public.case_members_id_seq OWNED BY public.case_members.id;

-- Name: case_signs; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.case_signs (
    id integer NOT NULL,
    case_id character varying(40) NOT NULL,
    pos integer NOT NULL,
    role character varying(20) NOT NULL,
    by character varying(40) NOT NULL,
    action character varying(20) NOT NULL,
    comment text NOT NULL,
    at timestamp without time zone NOT NULL,
    signature text NOT NULL
);

-- Name: case_signs_id_seq; Type: SEQUENCE; Schema: public; Owner: -

CREATE SEQUENCE public.case_signs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- Name: case_signs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -

ALTER SEQUENCE public.case_signs_id_seq OWNED BY public.case_signs.id;

-- Name: cases; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.cases (
    _id character varying(40) NOT NULL,
    case_no character varying(20) NOT NULL,
    report_date date,
    dispatch_date timestamp without time zone,
    case_type character varying(40) NOT NULL,
    summary text NOT NULL,
    address character varying(200) NOT NULL,
    phone character varying(30) NOT NULL,
    window_id character varying(40),
    org character varying(80) NOT NULL,
    worker_id character varying(40),
    status character varying(20) NOT NULL,
    created_at timestamp without time zone NOT NULL,
    CONSTRAINT ck_cases_status CHECK (((status)::text = ANY ((ARRAY['待主管簽核'::character varying, '派案退回'::character varying, '待指派'::character varying, '待約訪'::character varying, '服務中'::character varying, '待結案'::character varying, '已結案'::character varying, '已轉派'::character varying])::text[])))
);

-- Name: closure_steps; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.closure_steps (
    id integer NOT NULL,
    closure_id character varying(40) NOT NULL,
    pos integer NOT NULL,
    stage character varying(20) NOT NULL,
    by character varying(40) NOT NULL,
    role character varying(20) NOT NULL,
    action character varying(20) NOT NULL,
    note text NOT NULL,
    at timestamp without time zone NOT NULL,
    signature text NOT NULL
);

-- Name: closure_steps_id_seq; Type: SEQUENCE; Schema: public; Owner: -

CREATE SEQUENCE public.closure_steps_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- Name: closure_steps_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -

ALTER SEQUENCE public.closure_steps_id_seq OWNED BY public.closure_steps.id;

-- Name: closures; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.closures (
    _id character varying(40) NOT NULL,
    case_id character varying(40) NOT NULL,
    eval_date date NOT NULL,
    status_desc text NOT NULL,
    reasons jsonb NOT NULL,
    risk_factors jsonb NOT NULL,
    resources_given text NOT NULL,
    status character varying(20) NOT NULL,
    submitted_by character varying(40) NOT NULL,
    created_at timestamp without time zone NOT NULL,
    decision character varying(20) NOT NULL,
    chief_result character varying(20) NOT NULL,
    CONSTRAINT ck_closures_status CHECK (((status)::text = ANY ((ARRAY['待受案單位簽署'::character varying, '待窗口決定'::character varying, '待主管覆核'::character varying, '已核定'::character varying])::text[])))
);

-- Name: custody_reports; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.custody_reports (
    _id character varying(40) NOT NULL,
    author_id character varying(40) NOT NULL,
    author_name character varying(40) NOT NULL,
    status character varying(20) NOT NULL,
    data jsonb NOT NULL,
    parties jsonb NOT NULL,
    children jsonb NOT NULL,
    contacts jsonb NOT NULL,
    created_at timestamp without time zone NOT NULL,
    updated_at timestamp without time zone,
    submitted_at timestamp without time zone
);

-- Name: custody_reviews; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.custody_reviews (
    id integer NOT NULL,
    report_id character varying(40) NOT NULL,
    pos integer NOT NULL,
    by character varying(40) NOT NULL,
    role character varying(20) NOT NULL,
    action character varying(20) NOT NULL,
    comment text NOT NULL,
    at timestamp without time zone NOT NULL,
    signature text NOT NULL
);

-- Name: custody_reviews_id_seq; Type: SEQUENCE; Schema: public; Owner: -

CREATE SEQUENCE public.custody_reviews_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- Name: custody_reviews_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -

ALTER SEQUENCE public.custody_reviews_id_seq OWNED BY public.custody_reviews.id;

-- Name: recordings; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.recordings (
    _id character varying(40) NOT NULL,
    case_id character varying(40) NOT NULL,
    case_no character varying(20) NOT NULL,
    visit_id character varying(40),
    consent jsonb NOT NULL,
    uploader_id character varying(40) NOT NULL,
    uploader_name character varying(40) NOT NULL,
    uploader_role character varying(20) NOT NULL,
    file character varying(200) NOT NULL,
    ext character varying(10) NOT NULL,
    mime character varying(60) NOT NULL,
    size bigint,
    duration integer,
    status character varying(20) NOT NULL,
    engine character varying(40),
    error text,
    transcript text,
    transcribed_at timestamp without time zone,
    edited_at timestamp without time zone,
    edited_by character varying(40),
    summary text,
    summary_mode character varying(20),
    created_at timestamp without time zone NOT NULL,
    delete_after timestamp without time zone,
    audio_deleted_at timestamp without time zone
);

-- Name: safety_checks; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.safety_checks (
    _id character varying(40) NOT NULL,
    case_id character varying(40) NOT NULL,
    case_no character varying(20) NOT NULL,
    worker_id character varying(40) NOT NULL,
    worker_name character varying(40) NOT NULL,
    companion character varying(40) NOT NULL,
    companion_id character varying(40),
    companion_name character varying(40) NOT NULL,
    risks jsonb NOT NULL,
    emergency_contact character varying(80) NOT NULL,
    notes text NOT NULL,
    day_before_confirmed boolean NOT NULL,
    unconfirmed_reason text NOT NULL,
    after_hours boolean NOT NULL,
    late_reason text NOT NULL,
    depart_at timestamp without time zone NOT NULL,
    expected_return timestamp without time zone NOT NULL,
    checkin_at timestamp without time zone,
    status character varying(20) NOT NULL,
    CONSTRAINT ck_safety_status CHECK (((status)::text = ANY ((ARRAY['外訪中'::character varying, '已報平安'::character varying, '逾時未回報'::character varying, '求救'::character varying])::text[])))
);

-- Name: users; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.users (
    _id character varying(40) NOT NULL,
    username character varying(40) NOT NULL,
    password character varying(255) NOT NULL,
    name character varying(40) NOT NULL,
    role character varying(20) NOT NULL,
    org character varying(80) NOT NULL,
    mentor_id character varying(40),
    qualification jsonb,
    CONSTRAINT ck_users_role CHECK (((role)::text = ANY ((ARRAY['worker'::character varying, 'intern'::character varying, 'org_window'::character varying, 'window'::character varying, 'supervisor'::character varying])::text[])))
);

-- Name: visit_assessments; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.visit_assessments (
    id integer NOT NULL,
    visit_id character varying(40) NOT NULL,
    pos integer NOT NULL,
    dim character varying(20) NOT NULL,
    item character varying(40) NOT NULL,
    grade integer NOT NULL,
    note text NOT NULL,
    CONSTRAINT ck_assessment_grade CHECK (((grade >= 0) AND (grade <= 4)))
);

-- Name: visit_assessments_id_seq; Type: SEQUENCE; Schema: public; Owner: -

CREATE SEQUENCE public.visit_assessments_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- Name: visit_assessments_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -

ALTER SEQUENCE public.visit_assessments_id_seq OWNED BY public.visit_assessments.id;

-- Name: visit_reviews; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.visit_reviews (
    id integer NOT NULL,
    visit_id character varying(40) NOT NULL,
    pos integer NOT NULL,
    by character varying(40) NOT NULL,
    role character varying(20) NOT NULL,
    action character varying(20) NOT NULL,
    comment text NOT NULL,
    at timestamp without time zone NOT NULL,
    signature text NOT NULL
);

-- Name: visit_reviews_id_seq; Type: SEQUENCE; Schema: public; Owner: -

CREATE SEQUENCE public.visit_reviews_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

-- Name: visit_reviews_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -

ALTER SEQUENCE public.visit_reviews_id_seq OWNED BY public.visit_reviews.id;

-- Name: visits; Type: TABLE; Schema: public; Owner: -

CREATE TABLE public.visits (
    _id character varying(40) NOT NULL,
    case_id character varying(40) NOT NULL,
    worker_id character varying(40) NOT NULL,
    seq integer NOT NULL,
    author_id character varying(40),
    author_name character varying(40),
    author_role character varying(20),
    interval_note text,
    recording_id character varying(40),
    visit_date date NOT NULL,
    place character varying(40) NOT NULL,
    contact_changed boolean NOT NULL,
    accept_status character varying(20) NOT NULL,
    participants jsonb NOT NULL,
    saw_child boolean NOT NULL,
    no_child_reason text NOT NULL,
    child_view text NOT NULL,
    services jsonb NOT NULL,
    has_risk boolean NOT NULL,
    vulnerable jsonb NOT NULL,
    protection jsonb NOT NULL,
    risk_factors jsonb NOT NULL,
    risk_note text NOT NULL,
    summary text NOT NULL,
    status character varying(20) NOT NULL,
    submitted_at timestamp without time zone,
    CONSTRAINT ck_visits_seq CHECK ((seq >= 1)),
    CONSTRAINT ck_visits_status CHECK (((status)::text = ANY ((ARRAY['草稿'::character varying, '待帶領社工審核'::character varying, '待受案單位簽署'::character varying, '待派案窗口審核'::character varying, '待主管覆核'::character varying, '核定'::character varying, '退回'::character varying])::text[])))
);

-- Name: case_contacts id; Type: DEFAULT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_contacts ALTER COLUMN id SET DEFAULT nextval('public.case_contacts_id_seq'::regclass);

-- Name: case_items id; Type: DEFAULT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_items ALTER COLUMN id SET DEFAULT nextval('public.case_items_id_seq'::regclass);

-- Name: case_members id; Type: DEFAULT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_members ALTER COLUMN id SET DEFAULT nextval('public.case_members_id_seq'::regclass);

-- Name: case_signs id; Type: DEFAULT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_signs ALTER COLUMN id SET DEFAULT nextval('public.case_signs_id_seq'::regclass);

-- Name: closure_steps id; Type: DEFAULT; Schema: public; Owner: -

ALTER TABLE ONLY public.closure_steps ALTER COLUMN id SET DEFAULT nextval('public.closure_steps_id_seq'::regclass);

-- Name: custody_reviews id; Type: DEFAULT; Schema: public; Owner: -

ALTER TABLE ONLY public.custody_reviews ALTER COLUMN id SET DEFAULT nextval('public.custody_reviews_id_seq'::regclass);

-- Name: visit_assessments id; Type: DEFAULT; Schema: public; Owner: -

ALTER TABLE ONLY public.visit_assessments ALTER COLUMN id SET DEFAULT nextval('public.visit_assessments_id_seq'::regclass);

-- Name: visit_reviews id; Type: DEFAULT; Schema: public; Owner: -

ALTER TABLE ONLY public.visit_reviews ALTER COLUMN id SET DEFAULT nextval('public.visit_reviews_id_seq'::regclass);

-- Name: ai_logs ai_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.ai_logs
    ADD CONSTRAINT ai_logs_pkey PRIMARY KEY (_id);

-- Name: alerts alerts_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT alerts_pkey PRIMARY KEY (_id);

-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (_id);

-- Name: case_contacts case_contacts_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_contacts
    ADD CONSTRAINT case_contacts_pkey PRIMARY KEY (id);

-- Name: case_items case_items_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_items
    ADD CONSTRAINT case_items_pkey PRIMARY KEY (id);

-- Name: case_members case_members_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_members
    ADD CONSTRAINT case_members_pkey PRIMARY KEY (id);

-- Name: case_signs case_signs_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_signs
    ADD CONSTRAINT case_signs_pkey PRIMARY KEY (id);

-- Name: cases cases_case_no_key; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.cases
    ADD CONSTRAINT cases_case_no_key UNIQUE (case_no);

-- Name: cases cases_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.cases
    ADD CONSTRAINT cases_pkey PRIMARY KEY (_id);

-- Name: closure_steps closure_steps_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.closure_steps
    ADD CONSTRAINT closure_steps_pkey PRIMARY KEY (id);

-- Name: closures closures_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.closures
    ADD CONSTRAINT closures_pkey PRIMARY KEY (_id);

-- Name: custody_reports custody_reports_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.custody_reports
    ADD CONSTRAINT custody_reports_pkey PRIMARY KEY (_id);

-- Name: custody_reviews custody_reviews_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.custody_reviews
    ADD CONSTRAINT custody_reviews_pkey PRIMARY KEY (id);

-- Name: recordings recordings_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.recordings
    ADD CONSTRAINT recordings_pkey PRIMARY KEY (_id);

-- Name: safety_checks safety_checks_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.safety_checks
    ADD CONSTRAINT safety_checks_pkey PRIMARY KEY (_id);

-- Name: visits uq_visits_case_seq; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visits
    ADD CONSTRAINT uq_visits_case_seq UNIQUE (case_id, seq);

-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (_id);

-- Name: users users_username_key; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_username_key UNIQUE (username);

-- Name: visit_assessments visit_assessments_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visit_assessments
    ADD CONSTRAINT visit_assessments_pkey PRIMARY KEY (id);

-- Name: visit_reviews visit_reviews_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visit_reviews
    ADD CONSTRAINT visit_reviews_pkey PRIMARY KEY (id);

-- Name: visits visits_pkey; Type: CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visits
    ADD CONSTRAINT visits_pkey PRIMARY KEY (_id);

-- Name: ix_ai_logs_user_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_ai_logs_user_id ON public.ai_logs USING btree (user_id);

-- Name: ix_alerts_status; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_alerts_status ON public.alerts USING btree (status);

-- Name: ix_audit_at; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_audit_at ON public.audit_logs USING btree (at);

-- Name: ix_case_contacts_case_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_case_contacts_case_id ON public.case_contacts USING btree (case_id);

-- Name: ix_case_items_case_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_case_items_case_id ON public.case_items USING btree (case_id);

-- Name: ix_case_members_case_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_case_members_case_id ON public.case_members USING btree (case_id);

-- Name: ix_case_signs_case_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_case_signs_case_id ON public.case_signs USING btree (case_id);

-- Name: ix_cases_org_status; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_cases_org_status ON public.cases USING btree (org, status);

-- Name: ix_cases_worker; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_cases_worker ON public.cases USING btree (worker_id);

-- Name: ix_closure_steps_closure_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_closure_steps_closure_id ON public.closure_steps USING btree (closure_id);

-- Name: ix_closures_case_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_closures_case_id ON public.closures USING btree (case_id);

-- Name: ix_custody_reports_author_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_custody_reports_author_id ON public.custody_reports USING btree (author_id);

-- Name: ix_custody_reviews_report_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_custody_reviews_report_id ON public.custody_reviews USING btree (report_id);

-- Name: ix_recordings_case_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_recordings_case_id ON public.recordings USING btree (case_id);

-- Name: ix_safety_checks_case_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_safety_checks_case_id ON public.safety_checks USING btree (case_id);

-- Name: ix_visit_assessments_visit_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_visit_assessments_visit_id ON public.visit_assessments USING btree (visit_id);

-- Name: ix_visit_reviews_visit_id; Type: INDEX; Schema: public; Owner: -

CREATE INDEX ix_visit_reviews_visit_id ON public.visit_reviews USING btree (visit_id);

-- Name: ai_logs ai_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.ai_logs
    ADD CONSTRAINT ai_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(_id) ON DELETE CASCADE;

-- Name: alerts alerts_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT alerts_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: alerts alerts_visit_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.alerts
    ADD CONSTRAINT alerts_visit_id_fkey FOREIGN KEY (visit_id) REFERENCES public.visits(_id) ON DELETE SET NULL;

-- Name: audit_logs audit_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(_id);

-- Name: case_contacts case_contacts_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_contacts
    ADD CONSTRAINT case_contacts_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: case_items case_items_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_items
    ADD CONSTRAINT case_items_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: case_members case_members_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_members
    ADD CONSTRAINT case_members_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: case_signs case_signs_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.case_signs
    ADD CONSTRAINT case_signs_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: cases cases_window_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.cases
    ADD CONSTRAINT cases_window_id_fkey FOREIGN KEY (window_id) REFERENCES public.users(_id);

-- Name: cases cases_worker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.cases
    ADD CONSTRAINT cases_worker_id_fkey FOREIGN KEY (worker_id) REFERENCES public.users(_id);

-- Name: closure_steps closure_steps_closure_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.closure_steps
    ADD CONSTRAINT closure_steps_closure_id_fkey FOREIGN KEY (closure_id) REFERENCES public.closures(_id) ON DELETE CASCADE;

-- Name: closures closures_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.closures
    ADD CONSTRAINT closures_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: custody_reports custody_reports_author_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.custody_reports
    ADD CONSTRAINT custody_reports_author_id_fkey FOREIGN KEY (author_id) REFERENCES public.users(_id);

-- Name: custody_reviews custody_reviews_report_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.custody_reviews
    ADD CONSTRAINT custody_reviews_report_id_fkey FOREIGN KEY (report_id) REFERENCES public.custody_reports(_id) ON DELETE CASCADE;

-- Name: recordings fk_recordings_visit; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.recordings
    ADD CONSTRAINT fk_recordings_visit FOREIGN KEY (visit_id) REFERENCES public.visits(_id) ON DELETE SET NULL;

-- Name: recordings recordings_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.recordings
    ADD CONSTRAINT recordings_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: recordings recordings_uploader_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.recordings
    ADD CONSTRAINT recordings_uploader_id_fkey FOREIGN KEY (uploader_id) REFERENCES public.users(_id);

-- Name: safety_checks safety_checks_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.safety_checks
    ADD CONSTRAINT safety_checks_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: safety_checks safety_checks_companion_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.safety_checks
    ADD CONSTRAINT safety_checks_companion_id_fkey FOREIGN KEY (companion_id) REFERENCES public.users(_id);

-- Name: safety_checks safety_checks_worker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.safety_checks
    ADD CONSTRAINT safety_checks_worker_id_fkey FOREIGN KEY (worker_id) REFERENCES public.users(_id);

-- Name: users users_mentor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_mentor_id_fkey FOREIGN KEY (mentor_id) REFERENCES public.users(_id) ON DELETE SET NULL;

-- Name: visit_assessments visit_assessments_visit_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visit_assessments
    ADD CONSTRAINT visit_assessments_visit_id_fkey FOREIGN KEY (visit_id) REFERENCES public.visits(_id) ON DELETE CASCADE;

-- Name: visit_reviews visit_reviews_visit_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visit_reviews
    ADD CONSTRAINT visit_reviews_visit_id_fkey FOREIGN KEY (visit_id) REFERENCES public.visits(_id) ON DELETE CASCADE;

-- Name: visits visits_author_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visits
    ADD CONSTRAINT visits_author_id_fkey FOREIGN KEY (author_id) REFERENCES public.users(_id);

-- Name: visits visits_case_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visits
    ADD CONSTRAINT visits_case_id_fkey FOREIGN KEY (case_id) REFERENCES public.cases(_id) ON DELETE CASCADE;

-- Name: visits visits_recording_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visits
    ADD CONSTRAINT visits_recording_id_fkey FOREIGN KEY (recording_id) REFERENCES public.recordings(_id) ON DELETE SET NULL;

-- Name: visits visits_worker_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -

ALTER TABLE ONLY public.visits
    ADD CONSTRAINT visits_worker_id_fkey FOREIGN KEY (worker_id) REFERENCES public.users(_id);


-- Name: family_photos; Type: TABLE; Schema: public; Owner: -  （家系圖功能新增，由 SQLAlchemy 產生）
CREATE TABLE family_photos (
	_id VARCHAR(40) NOT NULL, 
	case_id VARCHAR(40) NOT NULL, 
	file VARCHAR(200) NOT NULL, 
	mime VARCHAR(60) NOT NULL, 
	by_id VARCHAR(40) NOT NULL, 
	by_name VARCHAR(40) NOT NULL, 
	mode VARCHAR(80), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	delete_after TIMESTAMP WITHOUT TIME ZONE, 
	PRIMARY KEY (_id), 
	FOREIGN KEY(case_id) REFERENCES cases (_id) ON DELETE CASCADE, 
	FOREIGN KEY(by_id) REFERENCES users (_id)
);

-- Name: family_maps; Type: TABLE; Schema: public; Owner: -  （家系圖功能新增，由 SQLAlchemy 產生）
CREATE TABLE family_maps (
	_id VARCHAR(40) NOT NULL, 
	case_id VARCHAR(40) NOT NULL, 
	case_no VARCHAR(20) NOT NULL, 
	version INTEGER NOT NULL, 
	drawn_at DATE NOT NULL, 
	by_id VARCHAR(40) NOT NULL, 
	by_name VARCHAR(40) NOT NULL, 
	source VARCHAR(10) NOT NULL, 
	photo_id VARCHAR(40), 
	informant VARCHAR(40), 
	people JSONB NOT NULL, 
	partners JSONB NOT NULL, 
	children JSONB NOT NULL, 
	emotions JSONB NOT NULL, 
	systems JSONB NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (_id), 
	CONSTRAINT uq_family_map_version UNIQUE (case_id, version), 
	CONSTRAINT ck_family_map_source CHECK (source IN ('手繪', '拍照辨識')), 
	FOREIGN KEY(case_id) REFERENCES cases (_id) ON DELETE CASCADE, 
	FOREIGN KEY(by_id) REFERENCES users (_id), 
	FOREIGN KEY(photo_id) REFERENCES family_photos (_id) ON DELETE SET NULL
);

