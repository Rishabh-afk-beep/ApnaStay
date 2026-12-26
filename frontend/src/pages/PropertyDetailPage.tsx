import { isAxiosError } from "axios";
import { useEffect, useRef, useState } from "react";
import { useLocation, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

// Fix Leaflet marker icon issues in Vite
import markerIcon from "leaflet/dist/images/marker-icon.png";
import markerShadow from "leaflet/dist/images/marker-shadow.png";

const DefaultIcon = L.icon({
  iconUrl: markerIcon,
  shadowUrl: markerShadow,
  iconAnchor: [12, 41],
  popupAnchor: [1, -34],
  tooltipAnchor: [16, -28],
});
L.Marker.prototype.options.icon = DefaultIcon;
import { searchProperties, getPropertyDetail, getPropertyReviews, submitInquiry, submitReview, addShortlist, removeShortlist, listShortlists, recordView, getApiErrorMessage, getOptimizedImageUrl } from "../lib/api";
import { Helmet } from "react-helmet-async";
import { Reveal } from "../components/ui/Reveal";
import { ListingCard } from "../components/listings/ListingCard";
import { useAuth } from "../lib/AuthContext";
import { Link } from "react-router-dom";
import { Icon } from "../lib/icons";
import { escapePopupHtml } from "../lib/leafletHoverPopup";
import { phoneWithCountryCode } from "../lib/phone";
import { loginState } from "../lib/returnTo";
import type { PropertyCard } from "../types";

export function PropertyDetailPage() {
  const { propertyId } = useParams<{ propertyId: string }>();
  const location = useLocation();
  const queryClient = useQueryClient();
  const mapRef = useRef<HTMLDivElement | null>(null);
  const mapInstanceRef = useRef<L.Map | null>(null);

  const [selectedImg, setSelectedImg] = useState(0);
  const [showInquiry, setShowInquiry] = useState(false);
  const [inquiryForm, setInquiryForm] = useState({ name: "", phone: "", message: "Hi, I am interested in this property." });
  const [inquirySent, setInquirySent] = useState(false);
  const [showReviewForm, setShowReviewForm] = useState(false);
  const [reviewForm, setReviewForm] = useState({ rating: 5, comment: "" });

  const { firebaseUser } = useAuth();
  const isLoggedIn = Boolean(firebaseUser);

  const propertyQuery = useQuery({
    queryKey: ["property-detail", propertyId],
    queryFn: () => getPropertyDetail(propertyId!),
    enabled: Boolean(propertyId),
    retry: false, // Do not retry on 404
  });

  const reviewsQuery = useQuery({
    queryKey: ["property-reviews", propertyId],
    queryFn: () => getPropertyReviews(propertyId!),
    enabled: Boolean(propertyId),
  });

  const similarPropertiesQuery = useQuery({
    queryKey: ["similar-properties", propertyQuery.data?.primary_college_id, propertyQuery.data?.property_type],
    queryFn: () => searchProperties({ 
      college_id: propertyQuery.data!.primary_college_id, 
      property_type: propertyQuery.data!.property_type,
      limit: 4 
    }),
    enabled: Boolean(propertyQuery.data?.primary_college_id),
  });

  const inquiryMutation = useMutation({
    mutationFn: () => submitInquiry(propertyId!, inquiryForm),
    onSuccess: () => {
      setInquirySent(true);
      setTimeout(() => { setShowInquiry(false); setInquirySent(false); }, 2000);
    },
  });

  const reviewMutation = useMutation({
    mutationFn: () => submitReview(propertyId!, reviewForm),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["property-reviews", propertyId] });
      queryClient.invalidateQueries({ queryKey: ["property-detail", propertyId] });
      setShowReviewForm(false);
      setReviewForm({ rating: 5, comment: "" });
    },
  });

  const shortlistsQuery = useQuery({
    queryKey: ["shortlists"],
    queryFn: listShortlists,
    enabled: isLoggedIn,
  });

  const isShortlisted = Boolean(
    shortlistsQuery.data?.some((s) => s.property_id === propertyId)
  );

  const shortlistMutation = useMutation({
    mutationFn: async (currentlySaved: boolean) => {
      if (currentlySaved) {
        await removeShortlist(propertyId!);
      } else {
        await addShortlist(propertyId!);
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["shortlists"] });
    },
  });

  // Record view on mount for authenticated users only
  useEffect(() => {
    if (propertyId && isLoggedIn) recordView(propertyId).catch(() => {});
  }, [propertyId, isLoggedIn]);

  // Map
  useEffect(() => {
    if (!mapRef.current || !propertyQuery.data) return;
    if (mapInstanceRef.current) { mapInstanceRef.current.remove(); mapInstanceRef.current = null; }

    const { latitude, longitude, title } = propertyQuery.data;
    const map = L.map(mapRef.current).setView([latitude, longitude], 15);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "© OpenStreetMap contributors",
    }).addTo(map);
    L.marker([latitude, longitude]).addTo(map).bindPopup(escapePopupHtml(title));
    mapInstanceRef.current = map;

    return () => { map.remove(); mapInstanceRef.current = null; };
  }, [propertyQuery.data]);

  const property = propertyQuery.data;
  const reviews = reviewsQuery.data ?? [];
  const similarProperties = similarPropertiesQuery.data?.items.filter((p: PropertyCard) => p.property_id !== propertyId).slice(0, 3) ?? [];

  if (propertyQuery.isLoading) {
    return (
      <main className="mx-auto max-w-5xl px-6 py-10">
        <div className="space-y-5">
          <div className="h-80 skeleton-shimmer rounded-3xl" />
          <div className="h-10 w-2/3 skeleton-shimmer" />
          <div className="h-6 w-1/2 skeleton-shimmer" />
        </div>
      </main>
    );
  }

  if (propertyQuery.isError) {
    const missing = isAxiosError(propertyQuery.error) && propertyQuery.error.response?.status === 404;
    return (
      <main className="mx-auto max-w-5xl px-6 py-20 text-center">
        <div className="rounded-3xl p-6 sm:p-16" style={{ background: "var(--surface-container-low)" }}>
          <Icon name="frown" className="w-16 h-16 mx-auto opacity-60 text-slate-400" />
          <h1 className="mt-6 text-3xl font-black" style={{ color: "var(--on-surface)" }}>{missing ? "Property Not Found" : "Unable to load property"}</h1>
          <p className="mt-4 text-slate-500">{missing ? "This property may have been removed or the link is invalid." : "Check your connection and try again."}</p>
          {!missing && <button className="btn-primary mt-4" onClick={() => propertyQuery.refetch()}>Retry</button>}
        </div>
      </main>
    );
  }


  if (!property) return null;
  const images = property.image_urls?.length ? property.image_urls : (property.cover_image_url ? [property.cover_image_url] : []);
  const mainImage = property.image_urls?.[0] || property.cover_image_url || "";

  return (
    <main className="mx-auto max-w-6xl px-4 sm:px-6 py-8 min-h-screen" style={{ background: "var(--surface)" }}>
      <Helmet>
        <title>{property.title} | NearMyColleges</title>
        <meta name="description" content={property.description || `View details for ${property.title} on NearMyColleges.`} />
        <meta property="og:title" content={`${property.title} - Rent: ₹${property.rent_min} to ₹${property.rent_max}`} />
        <meta property="og:description" content={property.description || `Looking for ${property.property_type.replace(/_/g, " ")}? View this listing.`} />
        <meta property="og:image" content={mainImage} />
        <meta property="og:type" content="website" />
        <meta name="twitter:card" content="summary_large_image" />
        <meta name="twitter:title" content={property.title} />
        <meta name="twitter:description" content={`Rent: ₹${property.rent_min} to ₹${property.rent_max}. ${property.description || ""}`} />
        <meta name="twitter:image" content={mainImage} />
      </Helmet>
      
      {/* ── Photo Gallery Grid ── */}
      <Reveal>
        {images.length > 0 ? (
          <div className="space-y-3">
            <div className="overflow-hidden rounded-3xl" style={{ boxShadow: "var(--shadow-ambient)" }}>
              <img
                src={getOptimizedImageUrl(images[selectedImg], 1000, 700)}
                alt={property.title}
                className="h-80 w-full object-cover md:h-[440px] transition-all duration-500"
              />
            </div>
            {images.length > 1 && (
              <div className="flex gap-2 overflow-x-auto py-1">
                {images.map((url, i) => (
                  <button
                    key={i}
                    aria-label={`Show photo ${i + 1} of ${images.length}`}
                    aria-pressed={selectedImg === i}
                    onClick={() => setSelectedImg(i)}
                    className="h-16 w-20 flex-shrink-0 overflow-hidden rounded-xl transition-all"
                    style={{
                      border: selectedImg === i ? "2px solid var(--primary-container)" : "2px solid transparent",
                      opacity: selectedImg === i ? 1 : 0.6,
                    }}
                  >
                    <img src={getOptimizedImageUrl(url, 200, 150)} alt="" className="h-full w-full object-cover" />
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <div
            className="flex h-64 items-center justify-center rounded-3xl"
            style={{ background: "linear-gradient(135deg, var(--surface-container) 0%, var(--surface-container-high) 100%)" }}
          >
            <Icon name="home" className="w-16 h-16 opacity-50 text-slate-400" />
          </div>
        )}
      </Reveal>

      {/* Main content grid */}
      <div className="mt-8 grid gap-8 md:grid-cols-3">
        {/* Left: Details */}
        <div className="md:col-span-2 space-y-6">
          <Reveal delayMs={60}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h1 className="text-3xl font-black" style={{ color: "var(--on-surface)", letterSpacing: "-0.02em" }}>
                  {property.title}
                </h1>
                {property.address_text && (
                  <p className="mt-1 text-sm" style={{ color: "var(--outline)" }}>{property.address_text}</p>
                )}
              </div>
              <div className="flex gap-2">
                <span className="badge badge-amber">{property.property_type.replace(/_/g, " ")}</span>
                {property.gender && property.gender !== "any" && (
                  <span className="badge badge-violet">{property.gender}</span>
                )}
              </div>
            </div>
          </Reveal>

          {/* Price panel */}
          <Reveal delayMs={110}>
            <div
              className="grid grid-cols-2 md:grid-cols-3 gap-4 rounded-2xl p-6"
              style={{ background: "var(--surface-container-low)" }}
            >
              <div>
                <p className="text-xs font-bold uppercase tracking-widest" style={{ color: "var(--outline)", letterSpacing: "0.05em" }}>
                  Rent / month
                </p>
                <p className="mt-2 text-xl font-black" style={{ color: "var(--on-surface)" }}>
                  ₹{property.rent_min.toLocaleString()} – ₹{property.rent_max.toLocaleString()}
                </p>
              </div>
              <div>
                <p className="text-xs font-bold uppercase tracking-widest" style={{ color: "var(--outline)", letterSpacing: "0.05em" }}>
                  Deposit
                </p>
                <p className="mt-2 text-xl font-black" style={{ color: "var(--on-surface)" }}>
                  ₹{property.security_deposit.toLocaleString()}
                </p>
              </div>
              <div>
                <p className="text-xs font-bold uppercase tracking-widest" style={{ color: "var(--outline)", letterSpacing: "0.05em" }}>
                  Rating
                </p>
                <p className="mt-2 text-xl font-black" style={{ color: "var(--primary)" }}>
                  ★ {property.rating_avg.toFixed(1)}
                  <span className="text-sm font-normal" style={{ color: "var(--outline)" }}> ({property.review_count})</span>
                </p>
              </div>
            </div>
          </Reveal>

          {/* Quick Info Chips */}
          <Reveal delayMs={140}>
            <div className="flex flex-wrap gap-2">
              {property.distance_km != null && (
                <span className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold"
                  style={{ background: "var(--surface-container-low)", color: "var(--on-surface-variant)" }}>
                  <Icon name="map_pin" className="w-3.5 h-3.5 text-current" /> {property.distance_km < 1 ? `${Math.round(property.distance_km * 1000)} m` : `${property.distance_km.toFixed(1)} km`} to college
                </span>
              )}
              {property.gender && property.gender !== "any" && (
                <span className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold"
                  style={{ background: "var(--surface-container-low)", color: "var(--on-surface-variant)" }}>
                  <Icon name={property.gender === "male" ? "user" : property.gender === "female" ? "user" : "users"} className="w-3.5 h-3.5 text-current" /> {property.gender === "male" ? "Boys Only" : property.gender === "female" ? "Girls Only" : "Co-ed"}
                </span>
              )}
              {property.food_available && (
                <span className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold"
                  style={{ background: "var(--surface-container-low)", color: "var(--on-surface-variant)" }}>
                  <Icon name="food" className="w-3.5 h-3.5 text-current" /> Food Included
                </span>
              )}
              {property.preferred_tenant && property.preferred_tenant !== "any" && (
                <span className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold"
                  style={{ background: "var(--surface-container-low)", color: "var(--on-surface-variant)" }}>
                  <Icon name="target" className="w-3.5 h-3.5 text-current" /> Preferred: {property.preferred_tenant.replace(/_/g, " ")}
                </span>
              )}
              {property.available_from && (
                <span className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold"
                  style={{ background: "var(--surface-container-low)", color: "var(--on-surface-variant)" }}>
                  <Icon name="calendar" className="w-3.5 h-3.5 text-current" /> Available from {property.available_from}
                </span>
              )}
              {property.maintenance_charge != null && property.maintenance_charge > 0 && (
                <span className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold"
                  style={{ background: "var(--surface-container-low)", color: "var(--on-surface-variant)" }}>
                  <Icon name="wrench" className="w-3.5 h-3.5 text-current" /> Maintenance: ₹{property.maintenance_charge.toLocaleString()}/mo
                </span>
              )}
              {property.notice_period_days != null && property.notice_period_days > 0 && (
                <span className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold"
                  style={{ background: "var(--surface-container-low)", color: "var(--on-surface-variant)" }}>
                  <Icon name="file_text" className="w-3.5 h-3.5 text-current" /> {property.notice_period_days} days notice
                </span>
              )}
            </div>
          </Reveal>

          {property.description && (
            <Reveal delayMs={160}>
              <div className="glass-card-static p-6">
                <h2 className="font-black" style={{ color: "var(--on-surface)" }}>About this property</h2>
                <p className="mt-3 text-sm leading-7" style={{ color: "var(--on-surface-variant)" }}>{property.description}</p>
              </div>
            </Reveal>
          )}

          {/* Key Details — comprehensive grid */}
          <Reveal delayMs={180}>
            <div className="glass-card-static p-6">
              <h2 className="font-black" style={{ color: "var(--on-surface)" }}>Key Details</h2>
              <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-3">
                {/* Top-level fields */}
                {property.gender && (
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "var(--outline)" }}>Gender</p>
                    <p className="mt-1 text-sm font-semibold capitalize" style={{ color: "var(--on-surface-variant)" }}>
                      {property.gender === "any" ? "Co-ed (Any)" : property.gender === "male" ? "Boys Only" : "Girls Only"}
                    </p>
                  </div>
                )}
                {property.food_available && (
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "var(--outline)" }}>Food</p>
                    <p className="mt-1 text-sm font-semibold" style={{ color: "var(--on-surface-variant)" }}>Included ✅</p>
                  </div>
                )}
                {property.maintenance_charge != null && property.maintenance_charge > 0 && (
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "var(--outline)" }}>Maintenance</p>
                    <p className="mt-1 text-sm font-semibold" style={{ color: "var(--on-surface-variant)" }}>₹{property.maintenance_charge.toLocaleString()}/mo</p>
                  </div>
                )}
                {property.notice_period_days != null && property.notice_period_days > 0 && (
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "var(--outline)" }}>Notice Period</p>
                    <p className="mt-1 text-sm font-semibold" style={{ color: "var(--on-surface-variant)" }}>{property.notice_period_days} days</p>
                  </div>
                )}
                {property.available_from && (
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "var(--outline)" }}>Available From</p>
                    <p className="mt-1 text-sm font-semibold" style={{ color: "var(--on-surface-variant)" }}>{property.available_from}</p>
                  </div>
                )}
                {property.preferred_tenant && property.preferred_tenant !== "any" && (
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-widest" style={{ color: "var(--outline)" }}>Preferred Tenant</p>
                    <p className="mt-1 text-sm font-semibold capitalize" style={{ color: "var(--on-surface-variant)" }}>{property.preferred_tenant.replace(/_/g, " ")}</p>
                  </div>
                )}

                {/* Metadata fields */}
                {property.metadata && Object.entries(property.metadata).map(([key, value]) => {
                  if (value == null || value === "") return null;
                  const formatKey = (k: string) => k.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase());
                  const formatVal = (v: unknown) => typeof v === "boolean" ? (v ? "Yes" : "No") : String(v);
                  return (
                    <div key={key}>
                      <p className="text-[10px] font-bold uppercase tracking-widest flex items-center gap-1.5" style={{ color: "var(--outline)" }}>
                        <Icon name={key} className="w-3.5 h-3.5 text-current" /> {formatKey(key)}
                      </p>
                      <p className="mt-1 text-sm font-semibold capitalize" style={{ color: "var(--on-surface-variant)" }}>
                        {formatVal(value)}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          </Reveal>

          {/* Amenities */}
          <Reveal delayMs={210}>
            <div className="glass-card-static p-6">
              <h2 className="font-black" style={{ color: "var(--on-surface)" }}>Amenities</h2>
              <div className="mt-4 flex flex-wrap gap-2">
                {property.amenities.map((a) => {
                  return (
                    <span
                      key={a}
                      className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-sm font-semibold"
                      style={{ background: "var(--surface-container-low)", color: "var(--on-surface-variant)" }}
                    >
                      <Icon name={a} className="w-4 h-4 text-current" /> {a.replace(/_/g, " ")}
                    </span>
                  );
                })}
              </div>
            </div>
          </Reveal>

          {/* Food */}
          {property.food_available && property.food_menu && (
            <Reveal delayMs={260}>
              <div className="glass-card-static p-6">
                <h2 className="font-black" style={{ color: "var(--on-surface)" }}>
                  <Icon name="food" className="inline w-5 h-5 mr-1.5 align-text-bottom text-current" /> Food Menu
                </h2>
                <p className="mt-3 text-sm leading-7" style={{ color: "var(--on-surface-variant)" }}>{property.food_menu}</p>
              </div>
            </Reveal>
          )}

          {/* Nearby Landmarks */}
          {property.nearby_landmarks && (
            <Reveal delayMs={270}>
              <div className="glass-card-static p-6">
                <h2 className="font-black" style={{ color: "var(--on-surface)" }}>
                  <Icon name="map_pin" className="inline w-5 h-5 mr-1.5 align-text-bottom text-current" /> Nearby Landmarks
                </h2>
                <p className="mt-3 text-sm leading-7" style={{ color: "var(--on-surface-variant)" }}>{property.nearby_landmarks}</p>
              </div>
            </Reveal>
          )}

          {/* Video Tour */}
          {property.video_tour_url && /^https?:\/\//i.test(property.video_tour_url) && (
            <Reveal delayMs={280}>
              <div className="glass-card-static p-6">
                <h2 className="font-black" style={{ color: "var(--on-surface)" }}>
                  <Icon name="video" className="inline w-5 h-5 mr-1.5 align-text-bottom text-current" /> Video Tour
                </h2>
                <a
                  href={property.video_tour_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-3 inline-flex items-center gap-2 rounded-xl px-5 py-3 text-sm font-bold transition-transform hover:scale-[1.02]"
                  style={{ background: "var(--primary-container)", color: "var(--on-primary-container)" }}
                >
                  <Icon name="play" className="inline w-4 h-4 mr-1.5 text-current" /> Watch Video Tour
                </a>
              </div>
            </Reveal>
          )}

          {/* House Rules */}
          {property.rules && (
            <Reveal delayMs={310}>
              <div className="glass-card-static p-6">
                <h2 className="font-black" style={{ color: "var(--on-surface)" }}>
                  <Icon name="clipboard" className="inline w-5 h-5 mr-1.5 align-text-bottom text-current" /> House Rules
                </h2>
                <p className="mt-3 text-sm leading-7" style={{ color: "var(--on-surface-variant)" }}>{property.rules}</p>
              </div>
            </Reveal>
          )}

          {/* Room Options */}
          {property.room_options && property.room_options.length > 0 && (
            <Reveal delayMs={330}>
              <div className="glass-card-static p-6">
                <h2 className="font-black" style={{ color: "var(--on-surface)" }}>Room Options</h2>
                <div className="mt-4 space-y-3">
                  {property.room_options.map((room, i) => (
                    <div
                      key={i}
                      className="flex items-center justify-between rounded-xl p-4"
                      style={{ background: "var(--surface-container-low)" }}
                    >
                      <span className="text-sm font-bold capitalize" style={{ color: "var(--on-surface)" }}>
                        {room.label}
                      </span>
                      <div className="flex items-center gap-3">
                        <span className="text-lg font-black" style={{ color: "var(--primary)" }}>
                          ₹{room.price.toLocaleString()}
                        </span>
                        <span
                          className="badge text-xs"
                          style={{
                            background: room.status === "available" ? "var(--success-container)" : "var(--surface-container-high)",
                            color: room.status === "available" ? "#065f46" : "var(--outline)",
                          }}
                        >
                          {room.status}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </Reveal>
          )}

          {/* Map */}
          <Reveal delayMs={360}>
            <div className="overflow-hidden rounded-2xl" style={{ border: "1px solid var(--glass-border)" }}>
              <div ref={mapRef} className="h-72 w-full" />
            </div>
            <a 
              href={`https://www.google.com/maps/dir/?api=1&destination=${property.latitude},${property.longitude}`} 
              target="_blank" rel="noopener noreferrer"
              className="mt-3 block w-full rounded-2xl py-3 text-center text-sm font-bold transition-transform hover:scale-[1.02]"
              style={{ background: "var(--primary-container)", color: "var(--on-primary-container)" }}
            >
              <Icon name="map" className="inline w-4 h-4 mr-1.5 text-current" /> Open for Directions
            </a>
          </Reveal>

          {/* Reviews */}
          <Reveal delayMs={410}>
            <div className="glass-card-static p-6">
              <div className="flex items-center justify-between">
                <h2 className="font-black" style={{ color: "var(--on-surface)" }}>Reviews ({reviews.length})</h2>
                <button
                  onClick={() => setShowReviewForm(!showReviewForm)}
                  className="btn-ghost !px-4 !py-2 text-xs"
                >
                  Write Review
                </button>
              </div>

              {showReviewForm && (
                <div className="mt-4 rounded-xl p-5" style={{ background: "var(--surface-container-low)" }}>
                  <div className="flex gap-1">
                    {[1, 2, 3, 4, 5].map((star) => (
                      <button
                        key={star}
                        onClick={() => setReviewForm({ ...reviewForm, rating: star })}
                        className="text-2xl transition-transform hover:scale-110"
                        style={{ color: star <= reviewForm.rating ? "#F59E0B" : "var(--outline-variant)" }}
                      >
                        ★
                      </button>
                    ))}
                  </div>
                  <textarea
                    value={reviewForm.comment}
                    onChange={(e) => setReviewForm({ ...reviewForm, comment: e.target.value })}
                    placeholder="Share your experience..."
                    aria-label="Your review"
                    maxLength={2000}
                    className="input-field mt-3"
                    rows={3}
                  />
                  <p className="mt-2 text-xs" style={{ color: "var(--outline)" }}>
                    You can post one review per property. Posting again replaces your earlier one.
                  </p>
                  {reviewMutation.isError && (
                    <p role="alert" className="mt-2 text-sm">
                      {getApiErrorMessage(reviewMutation.error, "Unable to post your review. Please try again.")}
                    </p>
                  )}
                  <button
                    onClick={() => reviewMutation.mutate()}
                    disabled={reviewMutation.isPending || !reviewForm.comment}
                    className="btn-primary mt-3 !text-xs disabled:opacity-50"
                  >
                    {reviewMutation.isPending ? "Submitting..." : "Submit Review"}
                  </button>
                </div>
              )}

              <div className="mt-5 space-y-3">
                {reviews.map((r) => (
                  <div key={r.review_id} className="rounded-xl p-4" style={{ background: "var(--surface-container-low)" }}>
                    <div className="flex items-center justify-between">
                      <span className="font-bold" style={{ color: "var(--on-surface)" }}>{r.user_name || "Student"}</span>
                      <div className="flex">
                        {Array.from({ length: r.rating }).map((_, i) => (
                          <span key={i} style={{ color: "#F59E0B" }}>★</span>
                        ))}
                      </div>
                    </div>
                    <p className="mt-2 text-sm leading-6" style={{ color: "var(--on-surface-variant)" }}>{r.comment}</p>
                    <p className="mt-1 text-xs" style={{ color: "var(--outline)" }}>{new Date(r.created_at).toLocaleDateString()}</p>
                  </div>
                ))}
                {reviews.length === 0 && (
                  <p className="text-sm" style={{ color: "var(--outline)" }}>No reviews yet. Be the first!</p>
                )}
              </div>
            </div>
          </Reveal>
        </div>

        {/* Right: Action sidebar */}
        <div className="space-y-4">
          <Reveal delayMs={60}>
            <div className="sticky top-24 space-y-3">

              {isLoggedIn ? (
                /* ── Logged-in: Show inquiry + shortlist ── */
                <>
                  <button
                    onClick={() => setShowInquiry(true)}
                    className="btn-primary w-full"
                  >
                    <Icon name="message" className="inline w-4 h-4 mr-1.5" /> Send Inquiry
                  </button>
                  <button
                    onClick={() => shortlistMutation.mutate(isShortlisted)}
                    disabled={shortlistMutation.isPending}
                    className="btn-ghost w-full"
                  >
                    {isShortlisted ? "✓ Shortlisted (Remove)" : "♥ Save to Shortlist"}
                  </button>

                  {/* Owner Contact Buttons */}
                  {property.owner_contact && (
                    <a
                      href={`tel:+${phoneWithCountryCode(property.owner_contact)}`}
                      className="flex w-full items-center justify-center gap-2 rounded-full py-3.5 text-sm font-bold transition hover:scale-[1.02]"
                      style={{ background: "var(--surface-container-low)", color: "var(--on-surface)", border: "1px solid var(--glass-border)" }}
                    >
                      <Icon name="phone" className="w-4 h-4 text-current" /> Call Owner
                    </a>
                  )}
                  {property.owner_whatsapp && (
                    <a
                      href={`https://wa.me/${phoneWithCountryCode(property.owner_whatsapp)}?text=${encodeURIComponent(`Hi, I saw "${property.title}" on NearMyColleges and I'm interested.`)}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex w-full items-center justify-center gap-2 rounded-full py-3.5 text-sm font-bold transition hover:scale-[1.02] text-green-800 dark:text-green-400"
                      style={{ background: "rgba(34, 197, 94, 0.08)", border: "1px solid rgba(34, 197, 94, 0.2)" }}
                    >
                      <Icon name="message" className="w-4 h-4 text-current" /> WhatsApp Owner
                    </a>
                  )}
                  {/* Commission notice */}
                  <div
                    className="rounded-2xl p-4 text-xs leading-5"
                    style={{ background: "var(--surface-container-low)", color: "var(--outline)" }}
                  >
                    <p className="font-bold mb-1 flex items-center gap-1.5" style={{ color: "var(--on-surface-variant)" }}>
                      <Icon name="info" className="w-4 h-4" /> Platform Commission
                    </p>
                    <p>
                      If you finalise this property through NearMyColleges, a platform commission fee
                      is charged to the owner. No extra charges for you!
                    </p>
                  </div>
                </>
              ) : (
                /* ── Guest: Show locked state ── */
                <>
                  <div
                    className="rounded-2xl p-5 text-center space-y-3"
                    style={{ background: "var(--surface-container-low)", border: "1.5px dashed var(--outline-variant)" }}
                  >
                    <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full text-2xl" style={{ background: "var(--surface-container-high)" }}>
                      <Icon name="security" className="w-6 h-6 text-slate-500" />
                    </div>
                    <div>
                      <p className="text-sm font-black" style={{ color: "var(--on-surface)" }}>Contact Locked</p>
                      <p className="mt-1 text-xs" style={{ color: "var(--outline)" }}>
                        Login to send an inquiry and connect with the owner through our platform.
                      </p>
                    </div>
                    <Link
                      to="/login"
                      state={loginState(location)}
                      className="btn-primary block w-full text-center"
                    >
                      <Icon name="user" className="inline w-4 h-4 mr-1.5" /> Login to Contact Owner
                    </Link>
                  </div>

                  {/* Teaser — what they'll get after login */}
                  <div
                    className="rounded-2xl p-4 space-y-2"
                    style={{ background: "var(--surface-container)", border: "1px solid var(--glass-border)" }}
                  >
                    <p className="text-xs font-bold uppercase tracking-widest" style={{ color: "var(--outline)" }}>What you get after login</p>
                    <div className="space-y-1 mt-2">
                      <p className="text-xs flex items-center gap-2" style={{ color: "var(--on-surface-variant)" }}><Icon name="message" className="w-3.5 h-3.5" /> Send direct inquiry to owner</p>
                      <p className="text-xs flex items-center gap-2" style={{ color: "var(--on-surface-variant)" }}><Icon name="heart" className="w-3.5 h-3.5" /> Save to shortlist</p>
                      <p className="text-xs flex items-center gap-2" style={{ color: "var(--on-surface-variant)" }}><Icon name="message" className="w-3.5 h-3.5" /> Call or WhatsApp the owner, where provided</p>
                      <p className="text-xs flex items-center gap-2" style={{ color: "var(--on-surface-variant)" }}><Icon name="security" className="w-3.5 h-3.5" /> Platform-verified listing</p>
                    </div>
                  </div>

                  <div
                    className="rounded-2xl p-4 text-xs leading-5"
                    style={{ background: "var(--surface-container-low)", color: "var(--outline)" }}
                  >
                    <p className="font-bold mb-1 flex items-center gap-1.5" style={{ color: "var(--on-surface-variant)" }}>
                      <Icon name="info" className="w-4 h-4" /> Platform Commission
                    </p>
                    <p>
                      A platform commission fee is charged to the owner when a deal is finalised.
                      This service is completely free for students!
                    </p>
                  </div>
                </>
              )}

              {/* WhatsApp Support (always visible) */}
              <a
                href={`https://wa.me/918152916235?text=${encodeURIComponent(`Hi, I saw "${property.title}" on NearMyColleges and I'm interested. Can you help me with more details?`)}`}
                target="_blank"
                rel="noopener noreferrer"
                className="w-full rounded-full py-3.5 text-center text-sm font-bold transition flex items-center justify-center gap-2 text-green-800 dark:text-green-400"
                style={{
                  background: "rgba(34, 197, 94, 0.08)",
                  border: "1px solid rgba(34, 197, 94, 0.2)",
                }}
              >
                <Icon name="message" className="w-4 h-4 text-current" /> WhatsApp Support
              </a>
            </div>
          </Reveal>
        </div>
      </div>


      {/* Similar Properties */}
      {similarProperties.length > 0 && (
        <Reveal delayMs={460} className="mt-16">
          <h2 className="text-2xl font-black" style={{ color: "var(--on-surface)" }}>Similar Properties</h2>
          <p className="mb-6 mt-1 text-sm" style={{ color: "var(--outline)" }}>
            Other {property.property_type.replace(/_/g, " ")} options nearby you might like
          </p>
          <div className="grid gap-6 md:grid-cols-3">
            {similarProperties.map((listing: PropertyCard) => (
              <ListingCard key={listing.property_id} listing={listing} />
            ))}
          </div>
        </Reveal>
      )}

      {/* Inquiry Modal */}
      {showInquiry && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center"
          style={{ background: "rgba(0,0,0,0.5)", backdropFilter: "blur(8px)" }}
          onClick={() => setShowInquiry(false)}
        >
          <div
            className="animate-scale-in mx-4 w-full max-w-md rounded-3xl p-7"
            style={{ background: "var(--surface-container-lowest)", boxShadow: "var(--shadow-ambient)" }}
            onClick={(e) => e.stopPropagation()}
          >
            <h2 className="text-xl font-black" style={{ color: "var(--on-surface)" }}>Send Inquiry</h2>
            <p className="mt-1 text-sm" style={{ color: "var(--outline)" }}>About: {property.title}</p>

            {inquirySent ? (
              <div
                className="mt-6 rounded-2xl p-6 text-center"
                style={{ background: "var(--success-container)", color: "#065f46" }}
              >
                <p className="text-3xl">✓</p>
                <p className="mt-2 font-bold">Inquiry sent successfully!</p>
              </div>
            ) : (
              <form className="mt-5 space-y-3" onSubmit={(event) => { event.preventDefault(); inquiryMutation.mutate(); }}>
                <input
                  value={inquiryForm.name}
                  onChange={(e) => setInquiryForm({ ...inquiryForm, name: e.target.value })}
                  aria-label="Your name" required maxLength={100} pattern={".*\\S.*"} autoComplete="name"
                  placeholder="Your name"
                  className="input-field"
                />
                <input
                  value={inquiryForm.phone}
                  onChange={(e) => setInquiryForm({ ...inquiryForm, phone: e.target.value })}
                  aria-label="Phone number" required type="tel" autoComplete="tel" pattern={"\\+?[\\s\\-]*([0-9][\\s\\-]*){10,15}"} title="Enter 10 to 15 digits, optionally starting with +"
                  placeholder="Phone number"
                  className="input-field"
                />
                <textarea
                  aria-label="Message" maxLength={2000}
                  value={inquiryForm.message}
                  onChange={(e) => setInquiryForm({ ...inquiryForm, message: e.target.value })}
                  rows={3}
                  className="input-field"
                />
                {inquiryMutation.isError && <p role="alert">{getApiErrorMessage(inquiryMutation.error, "Unable to send your inquiry. Please try again.")}</p>}
                <div className="flex gap-2 pt-1">
                  <button
                    type="submit"
                    disabled={inquiryMutation.isPending}
                    className="btn-primary flex-1 disabled:opacity-50"
                  >
                    {inquiryMutation.isPending ? "Sending..." : "Send Inquiry"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowInquiry(false)}
                    className="btn-ghost"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </main>
  );
}
