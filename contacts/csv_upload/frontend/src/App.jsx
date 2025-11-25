import React, { useCallback, useEffect, useMemo, useState } from "react";
import { uploadContactsCsv, fetchContacts } from "./api.js";

const PAGE_SIZE = 10;

function Summary({ summary }) {
  if (!summary) return null;
  return (
    <pre className={`summary ${summary.isError ? "error" : ""}`}>
      {summary.text}
    </pre>
  );
}

function UploadSection({ onUploaded, setSummary }) {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleFileChange = (event) => {
    setFile(event.target.files?.[0] ?? null);
  };

  const handleUpload = async (event) => {
    event.preventDefault();
    if (!file) {
      setSummary({ text: "Please choose a CSV file to upload.", isError: true });
      return;
    }
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setSummary({ text: "Selected file must have a .csv extension.", isError: true });
      return;
    }

    setLoading(true);
    setSummary({ text: "Uploading...", isError: false });
    try {
      const data = await uploadContactsCsv(file);
      const { created, updated, errors } = data;
      let text = `Created: ${created}\nUpdated: ${updated}`;
      if (errors && errors.length > 0) {
        text += `\nErrors:\n- ${errors.join("\n- ")}`;
      }
      setSummary({ text, isError: errors && errors.length > 0 });
      await onUploaded();
    } catch (error) {
      setSummary({
        text: `Error: ${error.message || String(error)}`,
        isError: true,
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="card">
      <h2>Upload CSV</h2>
      <p className="hint">
        CSV must contain <code>email</code> and <code>name</code> columns.
      </p>
      <div className="upload-row">
        <input type="file" accept=".csv" onChange={handleFileChange} />
        <button type="button" onClick={handleUpload} disabled={loading}>
          {loading ? "Uploading..." : "Upload"}
        </button>
      </div>
    </section>
  );
}

function ContactsTable({ items }) {
  if (!items.length) {
    return <p className="hint">No contacts found.</p>;
  }

  return (
    <table className="contacts-table">
      <thead>
        <tr>
          <th>Email</th>
          <th>Name</th>
          <th>Created</th>
          <th>Updated</th>
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <tr key={item.id}>
            <td>{item.email}</td>
            <td>{item.name}</td>
            <td>{item.created_at}</td>
            <td>{item.updated_at}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Pagination({ page, total, pageSize, onPageChange }) {
  const totalPages = useMemo(
    () => Math.max(1, Math.ceil(total / pageSize) || 1),
    [total, pageSize],
  );

  const goPrev = () => {
    if (page > 1) onPageChange(page - 1);
  };

  const goNext = () => {
    if (page < totalPages) onPageChange(page + 1);
  };

  return (
    <div className="pagination-row">
      <button type="button" onClick={goPrev} disabled={page <= 1}>
        Previous
      </button>
      <span id="pageInfo">
        Page {page} of {totalPages}
      </span>
      <button type="button" onClick={goNext} disabled={page >= totalPages}>
        Next
      </button>
    </div>
  );
}

export default function App() {
  const [contacts, setContacts] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [summary, setSummary] = useState(null);

  const loadPage = useCallback(
    async (nextPage = 1) => {
      setLoading(true);
      try {
        const data = await fetchContacts({
          page: nextPage,
          pageSize: PAGE_SIZE,
          query,
        });
        setContacts(data.items ?? []);
        setTotal(data.total ?? 0);
        setPage(data.page ?? nextPage);
      } catch (error) {
        setSummary({
          text: `Failed to load contacts: ${error.message || String(error)}`,
          isError: true,
        });
      } finally {
        setLoading(false);
      }
    },
    [query],
  );

  useEffect(() => {
    void loadPage(1);
  }, []); // initial load

  const handleSearch = async (event) => {
    event.preventDefault();
    await loadPage(1);
  };

  const handlePageChange = async (nextPage) => {
    await loadPage(nextPage);
  };

  return (
    <main className="container">
      <h1>Contacts CSV Upload (React)</h1>

      <UploadSection
        onUploaded={() => loadPage(1)}
        setSummary={setSummary}
      />

      <section className="card">
        <h2>Contacts</h2>
        <form className="search-row" onSubmit={handleSearch}>
          <input
            type="search"
            placeholder="Search by name or email"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" disabled={loading}>
            Search
          </button>
        </form>

        <Pagination
          page={page}
          total={total}
          pageSize={PAGE_SIZE}
          onPageChange={handlePageChange}
        />

        {loading ? (
          <p className="hint">Loading contacts...</p>
        ) : (
          <ContactsTable items={contacts} />
        )}

        <Summary summary={summary} />
      </section>
    </main>
  );
}


