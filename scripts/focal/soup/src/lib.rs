//! The libsoup 2.4 types used by WebKitGTK 4.0 and the Wry GTK backend.
use glib::translate::*;
use std::{ffi::CStr, mem::MaybeUninit, ptr};

glib::wrapper! {
    pub struct MessageHeaders(Boxed<ffi::SoupMessageHeaders>);
    match fn {
        copy => |p| glib::gobject_ffi::g_boxed_copy(ffi::soup_message_headers_get_type(), p as *mut _) as *mut _,
        free => |p| glib::gobject_ffi::g_boxed_free(ffi::soup_message_headers_get_type(), p as *mut _),
        type_ => || ffi::soup_message_headers_get_type(),
    }
}

impl MessageHeaders {
    pub fn response() -> Self {
        unsafe {
            from_glib_full(ffi::soup_message_headers_new(
                ffi::SOUP_MESSAGE_HEADERS_RESPONSE,
            ))
        }
    }

    pub fn append(&mut self, name: &str, value: &str) {
        unsafe {
            ffi::soup_message_headers_append(
                self.to_glib_none_mut().0,
                name.to_glib_none().0,
                value.to_glib_none().0,
            );
        }
    }

    pub fn foreach(&self, mut visit: impl FnMut(&str, &str)) {
        unsafe {
            let mut iter = MaybeUninit::uninit();
            ffi::soup_message_headers_iter_init(
                iter.as_mut_ptr(),
                mut_override(self.to_glib_none().0),
            );
            let (mut name, mut value) = (ptr::null(), ptr::null());
            while ffi::soup_message_headers_iter_next(iter.as_mut_ptr(), &mut name, &mut value) != 0
            {
                if let (Ok(name), Ok(value)) = (
                    CStr::from_ptr(name).to_str(),
                    CStr::from_ptr(value).to_str(),
                ) {
                    visit(name, value);
                }
            }
        }
    }
}

glib::wrapper! {
    pub struct Cookie(Boxed<ffi::SoupCookie>);
    match fn {
        copy => |p| ffi::soup_cookie_copy(mut_override(p)),
        free => |p| ffi::soup_cookie_free(p),
        type_ => || ffi::soup_cookie_get_type(),
    }
}

#[derive(Clone, Copy, PartialEq, Debug)]
#[non_exhaustive]
pub enum SameSitePolicy {
    None,
    Lax,
    Strict,
}

impl Cookie {
    pub fn new(name: &str, value: &str, domain: &str, path: &str, max_age: i32) -> Self {
        unsafe {
            from_glib_full(ffi::soup_cookie_new(
                name.to_glib_none().0,
                value.to_glib_none().0,
                domain.to_glib_none().0,
                path.to_glib_none().0,
                max_age,
            ))
        }
    }

    pub fn name(&mut self) -> Option<glib::GString> {
        unsafe { from_glib_none(ffi::soup_cookie_get_name(self.to_glib_none_mut().0)) }
    }
    pub fn value(&mut self) -> Option<glib::GString> {
        unsafe { from_glib_none(ffi::soup_cookie_get_value(self.to_glib_none_mut().0)) }
    }
    pub fn domain(&mut self) -> Option<glib::GString> {
        unsafe { from_glib_none(ffi::soup_cookie_get_domain(self.to_glib_none_mut().0)) }
    }
    pub fn path(&mut self) -> Option<glib::GString> {
        unsafe { from_glib_none(ffi::soup_cookie_get_path(self.to_glib_none_mut().0)) }
    }
    pub fn is_secure(&mut self) -> bool {
        unsafe { from_glib(ffi::soup_cookie_get_secure(self.to_glib_none_mut().0)) }
    }
    pub fn set_secure(&mut self, flag: bool) {
        unsafe { ffi::soup_cookie_set_secure(self.to_glib_none_mut().0, flag.into_glib()) }
    }
    pub fn is_http_only(&mut self) -> bool {
        unsafe { from_glib(ffi::soup_cookie_get_http_only(self.to_glib_none_mut().0)) }
    }
    pub fn set_http_only(&mut self, flag: bool) {
        unsafe { ffi::soup_cookie_set_http_only(self.to_glib_none_mut().0, flag.into_glib()) }
    }
    pub fn same_site_policy(&mut self) -> SameSitePolicy {
        match unsafe { ffi::soup_cookie_get_same_site_policy(self.to_glib_none_mut().0) } {
            ffi::SOUP_SAME_SITE_POLICY_STRICT => SameSitePolicy::Strict,
            ffi::SOUP_SAME_SITE_POLICY_LAX => SameSitePolicy::Lax,
            _ => SameSitePolicy::None,
        }
    }
    pub fn set_same_site_policy(&mut self, policy: SameSitePolicy) {
        let value = match policy {
            SameSitePolicy::Strict => ffi::SOUP_SAME_SITE_POLICY_STRICT,
            SameSitePolicy::Lax => ffi::SOUP_SAME_SITE_POLICY_LAX,
            SameSitePolicy::None => ffi::SOUP_SAME_SITE_POLICY_NONE,
        };
        unsafe { ffi::soup_cookie_set_same_site_policy(self.to_glib_none_mut().0, value) }
    }

    // libsoup 2 uses SoupDate here. libsoup 3 uses GDateTime at the same symbol names.
    pub fn expires_timestamp(&mut self) -> Option<i64> {
        unsafe {
            let date = ffi::soup_cookie_get_expires(self.to_glib_none_mut().0);
            (!date.is_null()).then(|| ffi::soup_date_to_time_t(date))
        }
    }
    pub fn set_expires_timestamp(&mut self, timestamp: i64) {
        unsafe {
            let date = ffi::soup_date_new_from_time_t(timestamp);
            if !date.is_null() {
                ffi::soup_cookie_set_expires(self.to_glib_none_mut().0, date);
                ffi::soup_date_free(date);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn headers_survive_a_glib_boxed_copy() {
        let mut headers = MessageHeaders::response();
        headers.append("X-Test", "first");
        let mut shared = headers.clone();
        shared.append("X-Other", "second");
        drop(shared);
        let mut seen = Vec::new();
        headers.foreach(|name, value| seen.push((name.to_owned(), value.to_owned())));
        assert_eq!(seen.len(), 2);
        assert!(seen.iter().any(|(n, v)| n == "X-Other" && v == "second"));
    }

    #[test]
    fn soup_date_and_cookie_flags_round_trip() {
        let mut cookie = Cookie::new("probe", "value", "example.invalid", "/", -1);
        assert_eq!(cookie.expires_timestamp(), None);
        cookie.set_expires_timestamp(1_800_000_000);
        cookie.set_secure(true);
        cookie.set_http_only(true);
        cookie.set_same_site_policy(SameSitePolicy::Strict);
        let mut copy = cookie.clone();
        drop(cookie);
        assert_eq!(copy.expires_timestamp(), Some(1_800_000_000));
        assert_eq!(copy.same_site_policy(), SameSitePolicy::Strict);
        assert!(copy.is_http_only() && copy.is_secure());
    }
}
