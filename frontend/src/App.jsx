
import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import "./App.css";
import GuideDirectory from "./components/GuideDirectory";
import AuthModal from "./components/AuthModal";

import heroImage from "./assets/hero.png";
import beachesImage from "./assets/beaches.jpg";
import cultureImage from "./assets/culture.jpg";
import wildlifeImage from "./assets/wildlife.jpg";
import travelImage from "./assets/travel.png";

const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const API_URL = `${API_BASE_URL}/ask`;

// ==========================================
// DESTINATION SUGGESTIONS
// ==========================================

const suggestions = [
  {
    icon: "🌴",
    title: "Beautiful beaches",
    question: "What are the most beautiful beaches in Sri Lanka?",
    image: beachesImage,
  },
  {
    icon: "🏛️",
    title: "Cultural attractions",
    question:
      "What are the most important cultural attractions in Sri Lanka?",
    image: cultureImage,
  },
  {
    icon: "🌿",
    title: "Nature and wildlife",
    question:
      "What are the best nature and wildlife experiences in Sri Lanka?",
    image: wildlifeImage,
  },
  {
    icon: "🚂",
    title: "Travel in Sri Lanka",
    question:
      "What are the popular tourist destinations in Sri Lanka?",
    image: travelImage,
  },
];
// ==========================================
// DESTINATION IMAGE LOADER
// ==========================================

const destinationImages = import.meta.glob(
  "./assets/destinations/**/*.{png,jpg,jpeg,webp}",
  {
    eager: true,
    import: "default",
  }
);

const formatName = (name) =>
  name
    .replace(/[_-]/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());

const destinationMap = {};

Object.entries(destinationImages).forEach(([path, image]) => {
  const parts = path.split("/");

  const provinceFolder = parts[3];
  const folder = parts[4];
  const fileName = parts[parts.length - 1];

  if (!provinceFolder || !folder) return;

  if (!destinationMap[provinceFolder]) {
    destinationMap[provinceFolder] = {
      name: formatName(provinceFolder),
      banner: null,
      districts: {},
    };
  }

  // Province banner
 if (folder === "ai-illustrations") {
  if (fileName.toLowerCase().includes("province-banner")) {
    destinationMap[provinceFolder].banner = image;
  }
  return;
}

  // District attractions
  if (!destinationMap[provinceFolder].districts[folder]) {
    destinationMap[provinceFolder].districts[folder] = {
      name: formatName(folder),
      images: [],
    };
  }

  destinationMap[provinceFolder].districts[folder].images.push({
    name: formatName(fileName.replace(/\.[^.]+$/, "")),
    image,
  });
});


// ==========================================
// MAIN APPLICATION
// ==========================================

function App() {
  const [chats, setChats] = useState([]);
  const [activeChatId, setActiveChatId] = useState(null);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [selectedProvince, setSelectedProvince] = useState(null);
  const [selectedDistrict, setSelectedDistrict] = useState(null);

  const [activeNav, setActiveNav] = useState("Home");
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);

  const [currentUser, setCurrentUser] = useState(null);
  const [authToken, setAuthToken] = useState(
  () => sessionStorage.getItem("ceylonova_token")
);

  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);
  const destinationsRef = useRef(null);
  const activeChat = chats.find(
    (chat) => chat.id === activeChatId
  );

  const messages = activeChat?.messages || [];

  // ==========================================
// LOAD SAVED CHAT HISTORY
// ==========================================

const fetchChats = async (token = authToken) => {
  if (!token) return;

  const response = await fetch(`${API_BASE_URL}/chats/`, {
    method: "GET",
    headers: {
      Authorization: `Bearer ${token}`,
    },
  });

  if (!response.ok) {
    throw new Error("Failed to load chat history.");
  }

  const data = await response.json();

  setChats(
    data.chats.map((chat) => ({
      id: chat.id,
      title: chat.title,
      messages: [],
    }))
  );
};


  // ==========================================
  // AUTO SCROLL
  // ==========================================

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, loading]);

  // ==========================================
// RESTORE AUTHENTICATED SESSION
// ==========================================

    useEffect(() => {
      const verifySession = async () => {
        const savedToken = sessionStorage.getItem("ceylonova_token");

        if (!savedToken) return;

        try {
          const response = await fetch(`${API_BASE_URL}/auth/me`, {
            headers: {
              Authorization: `Bearer ${savedToken}`,
            },
          });

          if (!response.ok) {
            throw new Error("Session expired");
          }

          const user = await response.json();

          setCurrentUser(user);
          setAuthToken(savedToken);

          // Load the user's saved conversations
          await fetchChats(savedToken);

        } catch (error) {
          sessionStorage.removeItem("ceylonova_token");
          setCurrentUser(null);
          setAuthToken(null);
          console.warn("Authentication session could not be restored.");
        }
      };

      verifySession();
    }, []);


  // ==========================================
  // CREATE NEW CHAT
  // ==========================================

  const createNewChat = () => {
    setActiveChatId(null);
    setQuestion("");
    setSelectedProvince(null);
    setSelectedDistrict(null);
    setActiveNav("Home");
    inputRef.current?.focus();
  };


  // ==========================================
  // SELECT CHAT
  // ==========================================

  const selectChat = async (chatId) => {
  setActiveChatId(chatId);
  setQuestion("");

  // Guest conversations are already stored in React state.
  if (!authToken) return;

  try {
    const response = await fetch(
      `${API_BASE_URL}/chats/${chatId}`,
      {
        headers: {
          Authorization: `Bearer ${authToken}`,
        },
      }
    );

    if (!response.ok) {
      throw new Error("Failed to load conversation.");
    }

    const data = await response.json();

    setChats((previous) =>
      previous.map((chat) =>
        chat.id === chatId
          ? {
              ...chat,
              title: data.chat.title,
              messages: data.messages,
            }
          : chat
      )
    );
  } catch (error) {
    console.error("Chat loading error:", error);
  }
};


  // ==========================================
  // UPDATE CHAT MESSAGES
  // ==========================================

  const updateMessages = (chatId, newMessages) => {
    setChats((previous) =>
      previous.map((chat) =>
        chat.id === chatId
          ? { ...chat, messages: newMessages }
          : chat
      )
    );
  };


  // ==========================================
  // SEND QUESTION TO FASTAPI
  // ==========================================

  const sendQuestion = async (event, suggestedQuestion) => {
  event?.preventDefault();

  const userQuestion = (
    suggestedQuestion || question
  ).trim();

  if (!userQuestion || loading) return;

  let chatId = activeChatId;
  const currentMessages = [...messages];

  setQuestion("");
  setSearchQuery("");
  setSearchOpen(false);
  setNotificationsOpen(false);
  setLoading(true);

  try {
    // ======================================
    // CREATE A CHAT IF ONE DOES NOT EXIST
    // ======================================

    if (!chatId) {

      if (authToken) {
        // Logged-in user: create chat in PostgreSQL
        const chatResponse = await fetch(
          `${API_BASE_URL}/chats/`,
          {
            method: "POST",
            headers: {
              Authorization: `Bearer ${authToken}`,
            },
          }
        );

        if (!chatResponse.ok) {
          throw new Error("Could not create a new conversation.");
        }

        const chatData = await chatResponse.json();

        chatId = chatData.chat.id;

      } else {
        // Guest user: temporary frontend conversation
        chatId = Date.now();
      }

      setChats((previous) => [
        {
          id: chatId,
          title:
            userQuestion.length > 35
              ? userQuestion.slice(0, 35) + "..."
              : userQuestion,
          messages: [],
        },
        ...previous,
      ]);

      setActiveChatId(chatId);
    }

    // ======================================
    // DISPLAY USER QUESTION
    // ======================================

    const userMessage = {
      role: "user",
      content: userQuestion,
    };

    const updatedMessages = [
      ...currentMessages,
      userMessage,
    ];

    updateMessages(chatId, updatedMessages);

    // ======================================
    // SEND QUESTION TO THE CORRECT ENDPOINT
    // ======================================

    let answer;

    if (authToken) {

      // Logged-in user: save question and answer in PostgreSQL
      const response = await fetch(
        `${API_BASE_URL}/chats/${chatId}/messages`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${authToken}`,
          },
          body: JSON.stringify({
            question: userQuestion,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Failed to save chat message."
        );
      }

      answer = data.answer.content;

    } else {

      // Guest user: use the existing public RAG endpoint
      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: userQuestion,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || `Server error: ${response.status}`
        );
      }

      answer = data.answer;
    }

    // ======================================
    // DISPLAY AI RESPONSE
    // ======================================

    updateMessages(chatId, [
      ...updatedMessages,
      {
        role: "assistant",
        content: answer,
      },
    ]);

    // Update the conversation title if necessary
    if (authToken && currentMessages.length === 0) {
      setChats((previous) =>
        previous.map((chat) =>
          chat.id === chatId
            ? {
                ...chat,
                title:
                  userQuestion.length > 60
                    ? userQuestion.slice(0, 60)
                    : userQuestion,
              }
            : chat
        )
      );
    }

  } catch (error) {
    console.error("Chat API error:", error);

    if (chatId) {
      updateMessages(chatId, [
        ...currentMessages,
        {
          role: "user",
          content: userQuestion,
        },
        {
          role: "assistant",
          content: `I'm sorry, I couldn't complete your request. ${
            error.message || "Please try again."
          }`,
        },
      ]);
    }

  } finally {
    setLoading(false);
  }
};

  // ==========================================
// USER AUTHENTICATION
// ==========================================

const handleAuthSubmit = async ({
  mode,
  name,
  email,
  password,
}) => {
  const endpoint =
    mode === "register"
      ? "/auth/register"
      : "/auth/login";

  const payload =
    mode === "register"
      ? {
          full_name: name,
          email,
          password,
        }
      : {
          email,
          password,
        };

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      data.detail || "Authentication failed. Please try again."
    );
  }

  sessionStorage.setItem(
    "ceylonova_token",
    data.access_token
  );

  setAuthToken(data.access_token);
  setCurrentUser(data.user);

  // Load saved conversations after authentication
  await fetchChats(data.access_token);

  setAuthModalOpen(false);

  return data;
};


// ==========================================
// USER LOGOUT
// ==========================================

  const handleLogout = () => {
  sessionStorage.removeItem("ceylonova_token");

  setAuthToken(null);
  setCurrentUser(null);

  setChats([]);
  setActiveChatId(null);
  setQuestion("");
};


  // ==========================================
  // TOP NAVIGATION ACTIONS
  // ==========================================

  const goHome = () => {
    createNewChat();
    setActiveNav("Home");
    setSearchOpen(false);
    setNotificationsOpen(false);
  };

  const goToDestinations = () => {
    setActiveNav("Destinations");
    setSelectedProvince(null);
    setSelectedDistrict(null);
    setSearchOpen(false);
    setNotificationsOpen(false);

    if (messages.length > 0) {
      setActiveChatId(null);
      setQuestion("");
    }

    window.setTimeout(() => {
      destinationsRef.current?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }, 0);
  };

  const goToTourGuides = () => {
  setActiveNav("Tour Guides");
  setSelectedProvince(null);
  setSelectedDistrict(null);
  setSearchOpen(false);
  setNotificationsOpen(false);
};

  const exploreExperiences = () => {
    setActiveNav("Experiences");
    sendQuestion(
      null,
      "What are the best cultural, adventure, nature, food, and local experiences to enjoy in Sri Lanka?"
    );
  };

  const submitSearch = (event) => {
    sendQuestion(event, searchQuery);
  };


  // ==========================================
  // DELETE CHAT
  // ==========================================

  const deleteChat = async (event, chatId) => {
  event.stopPropagation();

  try {
    // Delete from PostgreSQL for authenticated users
    if (authToken) {
      const response = await fetch(
        `${API_BASE_URL}/chats/${chatId}`,
        {
          method: "DELETE",
          headers: {
            Authorization: `Bearer ${authToken}`,
          },
        }
      );

      if (!response.ok) {
        throw new Error("Failed to delete conversation.");
      }
    }

    // Remove from frontend
    setChats((previous) =>
      previous.filter((chat) => chat.id !== chatId)
    );

    if (activeChatId === chatId) {
      setActiveChatId(null);
    }

  } catch (error) {
    console.error("Delete chat error:", error);
    alert(error.message);
  }
};


  // ==========================================
  // COPY AI ANSWER
  // ==========================================

  const copyAnswer = async (content) => {
    try {
      await navigator.clipboard.writeText(content);
    } catch (error) {
      console.error("Copy failed:", error);
    }
  };


  // ==========================================
  // APPLICATION UI
  // ==========================================

  return (
    <div className="app-layout">

      {/* ======================================
          SIDEBAR
      ====================================== */}

      <aside
        className={`sidebar ${
          sidebarOpen ? "sidebar-open" : "sidebar-closed"
        }`}
      >

        <div className="sidebar-top">

          <div className="sidebar-brand">
            <div className="brand-logo">
              <img
                src="/ceylonova-icon.png"
                alt="Ceylonova Logo"
              />
            </div>

            <div>
              <h2>Ceylonova</h2>
              <span>AI Travel Assistant</span>
            </div>
          </div>

          <button
            className="icon-button sidebar-toggle"
            onClick={() => setSidebarOpen(false)}
            title="Close sidebar"
          >
            ✕
          </button>

        </div>


        <button
          className="new-chat-button"
          onClick={createNewChat}
        >
          <span>＋</span>
          New chat
        </button>


        {/* CHAT HISTORY */}

        <div className="history-section">

          <p className="history-heading">
            YOUR CONVERSATIONS
          </p>

          {chats.length === 0 ? (

            <p className="empty-history">
              Your conversations will appear here.
            </p>

          ) : (

            chats.map((chat) => (
              <div
                key={chat.id}
                className={`history-item ${
                  activeChatId === chat.id ? "active" : ""
                }`}
                onClick={() => selectChat(chat.id)}
              >

                <span className="history-icon">
                  💬
                </span>

                <span className="history-title">
                  {chat.title}
                </span>

                <button
                  className="delete-chat"
                  onClick={(event) =>
                    deleteChat(event, chat.id)
                  }
                  title="Delete conversation"
                >
                  ×
                </button>

              </div>
            ))

          )}

        </div>


        {/* SIDEBAR FOOTER */}

        <div className="sidebar-footer">

          <div className="footer-logo">
            🇱🇰
          </div>

          <div>
            <strong>Explore Sri Lanka</strong>
            <p>Discover more. Travel better.</p>
          </div>

        </div>

      </aside>


      {/* ======================================
          MAIN CONTENT
      ====================================== */}

      <main className="main-content">

        {/* ======================================
            INTERACTIVE TOP NAVIGATION
        ====================================== */}

        <header className="topbar">
          <div className="topbar-brand-area">
            {!sidebarOpen && (
              <button
                className="icon-button menu-toggle"
                onClick={() => setSidebarOpen(true)}
                title="Open sidebar"
                aria-label="Open sidebar"
              >
                ☰
              </button>
            )}

            <div className="topbar-label">
              <span className="topbar-flag">🇱🇰</span>
              <div className="topbar-brand-text">
                <strong>Ceylonova</strong>
                <span>AI Travel Assistant</span>
              </div>
            </div>
          </div>

          <nav className="topbar-navigation" aria-label="Main navigation">
            <button
              className={`nav-link ${activeNav === "Home" ? "active" : ""}`}
              onClick={goHome}
            >
              <span className="nav-icon">⌂</span>
              <span>Home</span>
            </button>

            <button
              className={`nav-link ${activeNav === "Destinations" ? "active" : ""}`}
              onClick={goToDestinations}
            >
              <span className="nav-icon">⌖</span>
              <span>Destinations</span>
            </button>

            <button
              className={`nav-link ${activeNav === "Experiences" ? "active" : ""}`}
              onClick={exploreExperiences}
            >
              <span className="nav-icon">♧</span>
              <span>Experiences</span>
            </button>

            <button
              className={`nav-link ${activeNav === "Tour Guides" ? "active" : ""}`}
              onClick={goToTourGuides}
            >
              <span className="nav-icon">👤</span>
              <span>Tour Guides</span>
            </button>
          </nav>

          <div className="topbar-actions">
            <button
              className={`topbar-action-button ${searchOpen ? "selected" : ""}`}
              onClick={() => {
                setSearchOpen((previous) => !previous);
                setNotificationsOpen(false);
              }}
              title="Search"
              aria-label="Open search"
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <circle cx="10.8" cy="10.8" r="6.8" />
                <path d="M16 16l5 5" />
              </svg>
            </button>

            <div className="notification-wrapper">
              <button
                className={`topbar-action-button notification-button ${notificationsOpen ? "selected" : ""}`}
                onClick={() => {
                  setNotificationsOpen((previous) => !previous);
                  setSearchOpen(false);
                }}
                title="Travel reminders"
                aria-label="Open travel reminders"
                aria-expanded={notificationsOpen}
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
                  <path d="M10 21h4" />
                </svg>
                <span className="notification-dot"></span>
              </button>

              {notificationsOpen && (
                <div className="notification-panel">
                  <div className="notification-panel-heading">
                    <strong>Travel reminder</strong>
                    <button
                      onClick={() => setNotificationsOpen(false)}
                      aria-label="Close reminders"
                    >
                      ×
                    </button>
                  </div>

                  <div className="notification-content">
                    <span>✈️</span>
                    <div>
                      <strong>Plan ahead</strong>
                      <p>
                        Check opening hours, transport schedules, weather
                        conditions, and local travel guidance before visiting
                        a destination.
                      </p>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {currentUser ? (
  <>
              <span className="auth-user-name">
                {currentUser.full_name}
              </span>

              <button
                className="auth-login-button"
                onClick={handleLogout}
              >
                Sign Out
              </button>
            </>
          ) : (
            <button
              className="auth-login-button"
              onClick={() => setAuthModalOpen(true)}
            >
              Sign In
            </button>
          )}

            <div className="online-status">
              <span className="online-dot"></span>
              <span>AI Assistant</span>
            </div>
          </div>
        </header>

        {searchOpen && (
          <form className="topbar-search-panel" onSubmit={submitSearch}>
            <span className="search-panel-icon">⌕</span>
            <input
              type="text"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="Search destinations or ask about Sri Lanka..."
              autoFocus
              aria-label="Search Sri Lanka tourism"
            />
            <button type="submit" disabled={!searchQuery.trim() || loading}>
              Search
            </button>
            <button
              type="button"
              className="search-close-button"
              onClick={() => {
                setSearchOpen(false);
                setSearchQuery("");
              }}
              aria-label="Close search"
            >
              ×
            </button>
          </form>
        )}

        {/* TOUR GUIDE DIRECTORY */}

          {activeNav === "Tour Guides" && (
            <GuideDirectory />
          )}


        {/* ======================================
            WELCOME SCREEN
        ====================================== */}

        {messages.length === 0 && activeNav !== "Tour Guides" && (

          <section className="welcome-screen">

            {/* HERO BANNER */}

            <div className="hero-section">

              <img
                src={heroImage}
                alt="Beautiful Sri Lankan destination"
                className="hero-image"
              />

              <div className="hero-overlay">

                <span className="hero-tag">
                  DISCOVER SRI LANKA
                </span>

                <h1>
                  Your journey begins
                  <br />
                  with a question.
                </h1>

                <p>
                  Discover destinations, culture, nature and
                  experiences with your AI travel companion.
                </p>

              </div>

            </div>


            {/* ==================================
                INTERACTIVE DESTINATION EXPLORER
            ================================== */}

            <section
              className="districts-section destination-explorer"
              ref={destinationsRef}
            >
              <div className="districts-heading">
                <span>DISCOVER THE ISLAND</span>
                <h2>Explore Sri Lanka's Destinations</h2>
                <p>
                  Discover the beauty of Sri Lanka province by province.
                  Explore districts and find amazing places to visit.
                </p>
              </div>

              {!selectedProvince && (
                <div className="destination-grid">
                  {Object.entries(destinationMap).map(([provinceKey, province]) => {
                    const firstDistrict = Object.values(province.districts)[0];
                    const provinceImage =
                      province.banner || firstDistrict?.images[0]?.image || heroImage;

                    return (
                      <button
                        key={provinceKey}
                        className="destination-card province-card"
                        onClick={() => {
                          setSelectedProvince(provinceKey);
                          setSelectedDistrict(null);
                        }}
                      >
                        <div className="destination-card-image">
                          <img src={provinceImage} alt={province.name} loading="lazy" />
                        </div>
                        <div className="destination-card-content">
                          <h3>{province.name}</h3>
                          <p>{Object.keys(province.districts).length} districts</p>
                          <span className="destination-explore-link">
                            Explore Province →
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}

              {selectedProvince && !selectedDistrict && (
                <div className="destination-level">
                  <div className="destination-level-heading">
                    <button
                      className="destination-back-button"
                      onClick={() => setSelectedProvince(null)}
                    >
                      ← All Provinces
                    </button>
                    <div>
                      <h3>{destinationMap[selectedProvince]?.name}</h3>
                      <p>Select a district to explore its attractions.</p>
                    </div>
                  </div>

                  <div className="destination-grid">
                    {Object.entries(destinationMap[selectedProvince]?.districts || {}).map(
                      ([districtKey, district]) => (
                        <button
                          key={districtKey}
                          className="destination-card"
                          onClick={() => setSelectedDistrict(districtKey)}
                        >
                          <div className="destination-card-image">
                            <img
                              src={district.images[0]?.image || heroImage}
                              alt={district.name}
                              loading="lazy"
                            />
                          </div>
                          <div className="destination-card-content">
                            <h3>{district.name}</h3>
                            <p>{district.images.length} attractions</p>
                            <span className="destination-explore-link">
                              View Attractions →
                            </span>
                          </div>
                        </button>
                      )
                    )}
                  </div>
                </div>
              )}

              {selectedProvince && selectedDistrict && (
                <div className="destination-level">
                  <div className="destination-level-heading">
                    <button
                      className="destination-back-button"
                      onClick={() => setSelectedDistrict(null)}
                    >
                      ← Back to Districts
                    </button>
                    <div>
                      <h3>
                        {destinationMap[selectedProvince]?.districts[selectedDistrict]?.name}
                      </h3>
                      <p>Explore popular attractions and places to visit.</p>
                    </div>
                  </div>

                  <div className="attraction-grid">
                    {(destinationMap[selectedProvince]?.districts[selectedDistrict]?.images || []).map(
                      (item, index) => (
                        <div
                          key={`${selectedDistrict}-${index}`}
                          className="attraction-card"
                        >
                          <div className="attraction-image">
                            <img src={item.image} alt={item.name} loading="lazy" />
                          </div>
                          <div className="attraction-card-content">
                            <h4>{item.name}</h4>
                          </div>
                        </div>
                      )
                    )}
                  </div>
                </div>
              )}
            </section>


            {/* WELCOME HEADING */}

            <div className="welcome-heading">

              <span>Ayubowan! 👋</span>

              <h2>
                Where would you like to explore?
              </h2>

              <p>
                Ask me anything about travelling in Sri Lanka.
              </p>

            </div>


            {/* ==================================
                IMAGE-BASED DESTINATION CARDS
            ================================== */}

            <div className="suggestion-grid">

              {suggestions.map((item) => (

                <button
                  key={item.title}
                  className="suggestion-card"
                  onClick={(event) =>
                    sendQuestion(event, item.question)
                  }
                >

                  {/* CARD TEXT */}

                  <div className="suggestion-content">

                    <span className="suggestion-icon">
                      {item.icon}
                    </span>

                    <strong>
                      {item.title}
                    </strong>

                    <span className="suggestion-question">
                      {item.question}
                    </span>

                  </div>


                  {/* CARD IMAGE */}

                  <div className="suggestion-image">

                    <img
                      src={item.image}
                      alt={item.title}
                      loading="lazy"
                    />

                    <span className="suggestion-arrow">
                      ↗
                    </span>

                  </div>

                </button>

              ))}

            </div>

          </section>

        )}


        {/* ======================================
            CHAT CONVERSATION
        ====================================== */}

        {messages.length > 0 && activeNav !== "Tour Guides" && (

          <section className="conversation-area">

            <div className="messages-list">

              {messages.map((message, index) => (

                <div
                  key={index}
                  className={`chat-message ${message.role}`}
                >

                  <div className="chat-avatar">

                    {message.role === "assistant"
                      ? "🌴"
                      : "👤"}

                  </div>


                  <div className="chat-message-body">

                    <div className="message-header">

                      <strong>
                        {message.role === "assistant"
                          ? "Ceylonova"
                          : "You"}
                      </strong>

                    </div>


                    {/* AI RESPONSE */}

                    {message.role === "assistant" ? (

                      <div className="markdown-content">

                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                        >
                          {message.content}
                        </ReactMarkdown>

                        <button
                          className="copy-button"
                          onClick={() =>
                            copyAnswer(message.content)
                          }
                          title="Copy answer"
                        >
                          📋 Copy answer
                        </button>

                      </div>

                    ) : (

                      <p className="user-message-text">
                        {message.content}
                      </p>

                    )}

                  </div>

                </div>

              ))}


              {/* LOADING INDICATOR */}

              {loading && (

                <div className="chat-message assistant">

                  <div className="chat-avatar">
                    🌴
                  </div>

                  <div className="chat-message-body">

                    <div className="message-header">
                      <strong>Ceylonova</strong>
                    </div>

                    <div className="typing-indicator">

                      <span></span>
                      <span></span>
                      <span></span>

                      <p>
                        Exploring tourism information...
                      </p>

                    </div>

                  </div>

                </div>

              )}

              <div ref={messagesEndRef} />

            </div>

          </section>

        )}


        
      {/* ======================================
          MESSAGE INPUT
      ====================================== */}

      {activeNav !== "Tour Guides" && (
        <div className="input-section">

          <form
            className="message-form"
            onSubmit={sendQuestion}
          >

            <input
              ref={inputRef}
              type="text"
              value={question}
              onChange={(event) =>
                setQuestion(event.target.value)
              }
              placeholder="Ask anything about Sri Lanka..."
              disabled={loading}
            />

            <button
              type="submit"
              disabled={loading || !question.trim()}
            >
              {loading ? "..." : "↑"}
            </button>

          </form>

          <p className="input-disclaimer">
            Powered by AI and Sri Lanka tourism documents.
            Always verify important travel details.
          </p>

        </div>
      )}

            </main>

              <AuthModal
                isOpen={authModalOpen}
                onClose={() => setAuthModalOpen(false)}
                onSubmit={handleAuthSubmit}
              />

            </div>
      );
      }

      export default App;
