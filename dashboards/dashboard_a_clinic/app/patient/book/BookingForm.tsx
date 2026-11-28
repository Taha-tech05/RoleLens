'use client';

import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import Link from 'next/link';

interface DoctorOption {
  id: string;
  name: string;
}

interface BookingFormProps {
  patientId: string;
  patientName: string;
  doctors: DoctorOption[];
}

const TIME_SLOTS = ['09:00', '09:30', '10:00', '11:00', '13:00', '14:00', '15:30'];

export default function BookingForm({ patientId, patientName, doctors }: BookingFormProps) {
  const [doctorId, setDoctorId] = useState('');
  const [date, setDate] = useState('');
  const [time, setTime] = useState('');
  const [reason, setReason] = useState('');
  const [today, setToday] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [pending, setPending] = useState(false);

  useEffect(() => {
    setToday(new Date().toISOString().slice(0, 10));
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setSuccess('');

    if (!doctorId || !date || !time || !reason.trim()) {
      setError('Please fill in all fields.');
      return;
    }

    setPending(true);
    try {
      const response = await fetch('/api/bookings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          patientId,
          doctorId,
          date,
          time,
          reason: reason.trim(),
        }),
      });

      const data = await response.json().catch(() => ({}));

      if (response.status === 201) {
        setSuccess(`Appointment booked for ${date} at ${time}.`);
        setDoctorId('');
        setDate('');
        setTime('');
        setReason('');
      } else {
        setError(
          typeof data?.error === 'string' ? data.error : 'Unable to book appointment.',
        );
      }
    } catch {
      setError('Something went wrong. Please try again.');
    } finally {
      setPending(false);
    }
  }

  return (
    <form className="form" onSubmit={handleSubmit}>
      <p className="muted">Booking for {patientName}</p>
      <div className="form-row">
        <div className="field">
          <label htmlFor="doctor">Doctor</label>
          <select
            id="doctor"
            className="select"
            value={doctorId}
            onChange={(event) => setDoctorId(event.target.value)}
            required
          >
            <option value="">Select a doctor</option>
            {doctors.map((doctor) => (
              <option key={doctor.id} value={doctor.id}>
                {doctor.name}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="date">Date</label>
          <input
            id="date"
            className="input"
            type="date"
            min={today}
            value={date}
            onChange={(event) => setDate(event.target.value)}
            required
          />
        </div>
        <div className="field">
          <label htmlFor="time">Time</label>
          <select
            id="time"
            className="select"
            value={time}
            onChange={(event) => setTime(event.target.value)}
            required
          >
            <option value="">Select a time</option>
            {TIME_SLOTS.map((slot) => (
              <option key={slot} value={slot}>
                {slot}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="field">
        <label htmlFor="reason">Reason for visit</label>
        <textarea
          id="reason"
          className="textarea"
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          required
        />
      </div>
      {error ? <p className="form-error">{error}</p> : null}
      {success ? <p className="form-success">{success}</p> : null}
      <div className="actions">
        <button type="submit" className="btn btn-primary" disabled={pending}>
          {pending ? 'Booking...' : 'Book appointment'}
        </button>
        <Link href="/patient" className="btn btn-secondary">
          Back to dashboard
        </Link>
      </div>
    </form>
  );
}
