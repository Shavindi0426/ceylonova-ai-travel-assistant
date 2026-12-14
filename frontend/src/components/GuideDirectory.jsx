
import { useEffect, useState } from "react";

const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const DISTRICTS = [
  "Ampara", "Anuradhapura", "Badulla", "Batticaloa",
  "Colombo", "Galle", "Gampaha", "Hambantota",
  "Jaffna", "Kalutara", "Kandy", "Kegalle",
  "Kilinochchi", "Kurunegala", "Mannar", "Matale",
  "Matara", "Monaragala", "Mullaitivu", "Nuwara Eliya",
  "Polonnaruwa", "Puttalam", "Ratnapura",
  "Trincomalee", "Vavuniya"
];

// Convert Sri Lankan phone numbers into WhatsApp format
const formatWhatsAppNumber = (phone) => {
  let number = String(phone || "").replace(/\D/g, "");

  // Convert local format (0771234567) to 94771234567
  if (number.startsWith("0")) {
    number = "94" + number.slice(1);
  }

  return number;
};


function GuideDirectory() {
  const [guides, setGuides] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [district, setDistrict] = useState("");
  const [language, setLanguage] = useState("");
  const [guideType, setGuideType] = useState("");
  const [licenseStatus, setLicenseStatus] = useState("");

  const [searchTerm, setSearchTerm] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  const pageSize = 12;

  useEffect(() => {
    const fetchGuides = async () => {
      setLoading(true);
      setError("");

      try {
        const params = new URLSearchParams({
          page: String(page),
          page_size: String(pageSize),
        });

        if (district) params.append("district", district);
        if (language) params.append("language", language);
        if (guideType) params.append("guide_type", guideType);
        if (licenseStatus) {
          params.append("license_status", licenseStatus);
        }

        const response = await fetch(
          `${API_BASE_URL}/guides?${params.toString()}`
        );

        if (!response.ok) {
          throw new Error(`Unable to load guides (${response.status}).`);
        }

        const data = await response.json();

        setGuides(data.guides || []);
        setTotal(data.total || 0);
        setTotalPages(data.total_pages || 1);
      } catch (err) {
        console.error("Guide directory error:", err);
        setError(
          err.message ||
          "Unable to load tour guides. Please try again."
        );
      } finally {
        setLoading(false);
      }
    };

    fetchGuides();
  }, [district, language, guideType, licenseStatus, page]);

  const handleFilterChange = (setter) => (event) => {
    setter(event.target.value);
    setPage(1);
  };

  const filteredGuides = guides.filter((guide) =>
    (guide.guide_name || "")
      .toLowerCase()
      .includes(searchTerm.toLowerCase().trim())
  );

  const resetFilters = () => {
    setDistrict("");
    setLanguage("");
    setGuideType("");
    setLicenseStatus("");
    setSearchTerm("");
    setPage(1);
  };

  return (
    <section className="guide-directory">
      <div className="guide-heading">
        <span className="guide-eyebrow">EXPLORE LOCAL EXPERTISE</span>
        <h1>Find Your Tour Guide</h1>
        <p>
          Discover registered tour guides to help you explore
          the beauty and culture of Sri Lanka.
        </p>
      </div>

      <div className="guide-search">
        <input
          type="search"
          placeholder="Search guides by name..."
          value={searchTerm}
          onChange={(event) => setSearchTerm(event.target.value)}
          aria-label="Search guides by name"
        />
      </div>

      <div className="guide-filters">
        <select
          value={district}
          onChange={handleFilterChange(setDistrict)}
          aria-label="Filter by district"
        >
          <option value="">All districts</option>
          {DISTRICTS.map((item) => (
            <option key={item} value={item}>{item}</option>
          ))}
        </select>

        <input
          type="text"
          placeholder="Language (e.g. English)"
          value={language}
          onChange={handleFilterChange(setLanguage)}
          aria-label="Filter by language"
        />

        <select
          value={guideType}
          onChange={handleFilterChange(setGuideType)}
          aria-label="Filter by guide type"
        >
          <option value="">All guide types</option>
          <option value="NATIONAL">National</option>
          <option value="CHAFFEUR">Chauffeur</option>
          <option value="AREA">Area</option>
        </select>

        <select
          value={licenseStatus}
          onChange={handleFilterChange(setLicenseStatus)}
          aria-label="Filter by licence status"
        >
          <option value="">All licence statuses</option>
          <option value="Valid">Valid</option>
          <option value="Expired">Expired</option>
          <option value="Unknown">Unknown</option>
        </select>

        <button type="button" onClick={resetFilters}>
          Reset filters
        </button>
      </div>

      <div className="guide-results-heading">
        <h2>Registered Tour Guides</h2>
        <span>{total} guides found</span>
      </div>

      {loading && (
        <div className="guide-message">
          Loading tour guides...
        </div>
      )}

      {!loading && error && (
        <div className="guide-error">
          {error}
          <button onClick={() => setPage((current) => current)}>
            Retry
          </button>
        </div>
      )}

      {!loading && !error && filteredGuides.length === 0 && (
        <div className="guide-message">
          No tour guides found. Try changing your search or filters.
        </div>
      )}

      {!loading && !error && filteredGuides.length > 0 && (
        <div className="guide-grid">
          {filteredGuides.map((guide) => (
            <article className="guide-card" key={guide.guide_id}>
              <div className="guide-card-top">
                <div className="guide-avatar">
                  {(guide.guide_name || "G").charAt(0).toUpperCase()}
                </div>

                <span
                  className={`license-badge ${
                    guide.license_status === "Valid"
                      ? "license-valid"
                      : guide.license_status === "Expired"
                      ? "license-expired"
                      : "license-unknown"
                  }`}
                >
                  {guide.license_status || "Unknown"}
                </span>
              </div>

              <div className="guide-card-content">
                <h3>{guide.guide_name || "Name unavailable"}</h3>
                <p className="guide-type">
                  {guide.guide_type || "Tour Guide"}
                </p>

                <div className="guide-details">
                  <p>
                    <strong>District:</strong>{" "}
                    {guide.search_districts || "Not specified"}
                  </p>

                  <p>
                    <strong>Languages:</strong>{" "}
                    {guide.languages || "Not specified"}
                  </p>

                  <p>
                    <strong>Registration:</strong>{" "}
                    {guide.registration_number || "Not available"}
                  </p>

                  <p>
                    <strong>Address:</strong>{" "}
                    {guide.address || "Not available"}
                  </p>
                </div>

                
                
                
                <div className="guide-contact">

                {guide.contact_number && (
                    <div className="guide-phone-details">
                    <span>📞</span>
                    <a href={`tel:${guide.contact_number}`}>
                        {guide.contact_number}
                    </a>

                    <button
                        type="button"
                        onClick={() =>
                        navigator.clipboard.writeText(guide.contact_number)
                        }
                    >
                        Copy
                    </button>
                    </div>
                )}

                {guide.contact_number_2 && (
                    <div className="guide-phone-details">
                    <span>📞</span>
                    <a href={`tel:${guide.contact_number_2}`}>
                        {guide.contact_number_2}
                    </a>

                    <button
                        type="button"
                        onClick={() =>
                        navigator.clipboard.writeText(guide.contact_number_2)
                        }
                    >
                        Copy
                    </button>
                    </div>
                )}

                {guide.email && (
                    <div className="guide-email-details">
                    ✉️
                    <a href={`mailto:${guide.email}`}>
                        {guide.email}
                    </a>
                    </div>
                )}

                </div>



              </div>
            </article>
          ))}
        </div>
      )}

      {!loading && !error && totalPages > 1 && (
        <div className="guide-pagination">
          <button
            onClick={() => setPage((current) => Math.max(1, current - 1))}
            disabled={page === 1}
          >
            Previous
          </button>

          <span>
            Page {page} of {totalPages}
          </span>

          <button
            onClick={() =>
              setPage((current) => Math.min(totalPages, current + 1))
            }
            disabled={page === totalPages}
          >
            Next
          </button>
        </div>
      )}
    </section>
  );
}

export default GuideDirectory;
