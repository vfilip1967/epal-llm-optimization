
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;

COMMENT ON EXTENSION vector IS 'vector data type and ivfflat and hnsw access methods';

CREATE TABLE public.admin_audit (
    id bigint NOT NULL,
    ts timestamp with time zone DEFAULT now() NOT NULL,
    username text,
    action text,
    detail text
);

CREATE SEQUENCE public.admin_audit_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.admin_audit_id_seq OWNED BY public.admin_audit.id;

CREATE TABLE public.book_chunks (
    id integer NOT NULL,
    course text NOT NULL,
    sec text NOT NULL,
    page integer NOT NULL,
    text text NOT NULL,
    embedding public.vector(1024) NOT NULL
);

CREATE SEQUENCE public.book_chunks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.book_chunks_id_seq OWNED BY public.book_chunks.id;

CREATE TABLE public.chat_log (
    id bigint NOT NULL,
    ts timestamp with time zone DEFAULT now() NOT NULL,
    question text NOT NULL,
    answer text,
    found boolean,
    blocked boolean,
    top_sim real,
    n_sources integer,
    secs real,
    rating smallint
);

CREATE SEQUENCE public.chat_log_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.chat_log_id_seq OWNED BY public.chat_log.id;

CREATE TABLE public.chunks (
    id integer NOT NULL,
    doc_id integer,
    ord integer,
    text text NOT NULL,
    embedding public.vector(1024)
);

CREATE SEQUENCE public.chunks_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.chunks_id_seq OWNED BY public.chunks.id;

CREATE TABLE public.documents (
    id integer NOT NULL,
    source text NOT NULL,
    url text NOT NULL,
    title text,
    kind text,
    published timestamp with time zone,
    modified timestamp with time zone,
    categories text[],
    content text,
    excluded boolean DEFAULT false NOT NULL,
    excluded_reason text,
    valid_from date,
    valid_until date,
    note_kind text,
    created_by text
);

CREATE SEQUENCE public.documents_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.documents_id_seq OWNED BY public.documents.id;

CREATE TABLE public.error_reports (
    id bigint NOT NULL,
    ts timestamp with time zone DEFAULT now() NOT NULL,
    chat_id bigint,
    question text NOT NULL,
    answer text,
    wrong text NOT NULL,
    correct text,
    status text DEFAULT 'new'::text NOT NULL,
    handled_by text,
    handled_at timestamp with time zone,
    CONSTRAINT error_reports_status_check CHECK ((status = ANY (ARRAY['new'::text, 'done'::text])))
);

CREATE SEQUENCE public.error_reports_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.error_reports_id_seq OWNED BY public.error_reports.id;

CREATE TABLE public.events (
    id integer NOT NULL,
    doc_id integer,
    kind text,
    direction text,
    country text,
    city text,
    partner text,
    start_date date,
    end_date date,
    program text,
    evidence text,
    status text DEFAULT 'pending'::text NOT NULL,
    note text,
    created timestamp with time zone DEFAULT now()
);

CREATE TABLE public.events_done (
    doc_id integer NOT NULL,
    n integer,
    ts timestamp with time zone DEFAULT now(),
    err text
);

CREATE SEQUENCE public.events_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.events_id_seq OWNED BY public.events.id;

CREATE TABLE public.explanations (
    ch integer NOT NULL,
    n integer NOT NULL,
    text text NOT NULL,
    checked_by text,
    checked_at timestamp with time zone,
    created timestamp with time zone DEFAULT now() NOT NULL
);

CREATE TABLE public.lesson_plans (
    id integer NOT NULL,
    sec text NOT NULL,
    status text DEFAULT 'queued'::text NOT NULL,
    text text,
    warnings text,
    created_by text NOT NULL,
    created timestamp with time zone DEFAULT now() NOT NULL,
    approved_by text,
    approved_at timestamp with time zone,
    CONSTRAINT lesson_plans_status_check CHECK ((status = ANY (ARRAY['queued'::text, 'running'::text, 'draft'::text, 'approved'::text, 'failed'::text])))
);

CREATE SEQUENCE public.lesson_plans_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

ALTER SEQUENCE public.lesson_plans_id_seq OWNED BY public.lesson_plans.id;

CREATE TABLE public.users (
    username text NOT NULL,
    pw_hash text NOT NULL,
    role text NOT NULL,
    active boolean DEFAULT true NOT NULL,
    must_change boolean DEFAULT true NOT NULL,
    pwver integer DEFAULT 1 NOT NULL,
    created timestamp with time zone DEFAULT now() NOT NULL,
    last_login timestamp with time zone,
    CONSTRAINT users_role_check CHECK ((role = ANY (ARRAY['editor'::text, 'admin'::text])))
);

ALTER TABLE ONLY public.admin_audit ALTER COLUMN id SET DEFAULT nextval('public.admin_audit_id_seq'::regclass);

ALTER TABLE ONLY public.book_chunks ALTER COLUMN id SET DEFAULT nextval('public.book_chunks_id_seq'::regclass);

ALTER TABLE ONLY public.chat_log ALTER COLUMN id SET DEFAULT nextval('public.chat_log_id_seq'::regclass);

ALTER TABLE ONLY public.chunks ALTER COLUMN id SET DEFAULT nextval('public.chunks_id_seq'::regclass);

ALTER TABLE ONLY public.documents ALTER COLUMN id SET DEFAULT nextval('public.documents_id_seq'::regclass);

ALTER TABLE ONLY public.error_reports ALTER COLUMN id SET DEFAULT nextval('public.error_reports_id_seq'::regclass);

ALTER TABLE ONLY public.events ALTER COLUMN id SET DEFAULT nextval('public.events_id_seq'::regclass);

ALTER TABLE ONLY public.lesson_plans ALTER COLUMN id SET DEFAULT nextval('public.lesson_plans_id_seq'::regclass);

ALTER TABLE ONLY public.admin_audit
    ADD CONSTRAINT admin_audit_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.book_chunks
    ADD CONSTRAINT book_chunks_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.chat_log
    ADD CONSTRAINT chat_log_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.chunks
    ADD CONSTRAINT chunks_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT documents_url_key UNIQUE (url);

ALTER TABLE ONLY public.error_reports
    ADD CONSTRAINT error_reports_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.events_done
    ADD CONSTRAINT events_done_pkey PRIMARY KEY (doc_id);

ALTER TABLE ONLY public.events
    ADD CONSTRAINT events_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.explanations
    ADD CONSTRAINT explanations_pkey PRIMARY KEY (ch, n);

ALTER TABLE ONLY public.lesson_plans
    ADD CONSTRAINT lesson_plans_pkey PRIMARY KEY (id);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (username);

CREATE INDEX chat_log_ts ON public.chat_log USING btree (ts);

CREATE INDEX chunks_doc_idx ON public.chunks USING btree (doc_id);

CREATE INDEX chunks_emb_idx ON public.chunks USING hnsw (embedding public.vector_cosine_ops);

ALTER TABLE ONLY public.chunks
    ADD CONSTRAINT chunks_doc_id_fkey FOREIGN KEY (doc_id) REFERENCES public.documents(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.events
    ADD CONSTRAINT events_doc_id_fkey FOREIGN KEY (doc_id) REFERENCES public.documents(id) ON DELETE CASCADE;

